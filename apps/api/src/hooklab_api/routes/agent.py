"""Agent runs on a report: the analysis graph with its interrupts, and Ask Hook Lab chat (M8).

Runs are synchronous graph invocations in the threadpool. A thread is claimed atomically
(``claim_agent_thread``) before it is driven, so two requests never run one thread at once.
State lives in the Postgres checkpointer, so a paused run resumes after an API restart.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException, status
from fastapi.concurrency import run_in_threadpool

from hooklab_api.limits import enforce
from hooklab_api.schemas import (
    AgentRunOut,
    AgentThreadOut,
    AnalysisResultOut,
    AnalysisStartIn,
    ChatIn,
    ChatTurnOut,
    InterruptOut,
    ResumeIn,
    TraceEventOut,
)
from hooklab_api.security import PrincipalDep
from hooklab_api.state import AgentDep, DbDep
from hooklab_core.agent.graph import AgentError, AgentService, RunView
from hooklab_core.db import repo

log = logging.getLogger(__name__)
router = APIRouter(tags=["agent"])

_TRACE_FIELDS = frozenset(TraceEventOut.model_fields)


def _out(agent: AgentService, view: RunView, report_id: uuid.UUID) -> AgentRunOut:
    analysis = None
    if view.kind == "analyze" and view.result is not None:
        analysis = AnalysisResultOut.model_validate(view.result)
    return AgentRunOut(
        thread_id=uuid.UUID(view.thread_id),
        report_id=report_id,
        kind=view.kind,
        status=view.status,
        interrupt=None if view.interrupt is None else InterruptOut.model_validate(view.interrupt),
        analysis=analysis,
        turns=[ChatTurnOut.model_validate(t) for t in view.turns],
        trace=[
            TraceEventOut.model_validate({k: v for k, v in e.items() if k in _TRACE_FIELDS})
            for e in view.trace
        ],
        cost_inr=round(agent.llm.ledger.spent_run(view.thread_id), 4),
    )


def _drive(db: DbDep, thread_id: uuid.UUID, run: Callable[[], RunView]) -> RunView:
    """Run a claimed thread and record where it stopped."""
    try:
        view = run()
    except AgentError:
        repo.set_agent_thread_status(db.engine, thread_id, "failed")
        raise
    except Exception:
        log.exception("agent run %s failed", thread_id)
        repo.set_agent_thread_status(db.engine, thread_id, "failed")
        raise
    repo.set_agent_thread_status(db.engine, thread_id, view.status)
    return view


def _thread(db: DbDep, principal: PrincipalDep, thread_id: uuid.UUID) -> repo.AgentThreadRow:
    row = repo.get_agent_thread(db.engine, principal.workspace_id, thread_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such agent run.")
    return row


async def _report_exists(db: DbDep, principal: PrincipalDep, report_id: uuid.UUID) -> None:
    row = await run_in_threadpool(repo.get_report, db.engine, principal.workspace_id, report_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such report.")


def _busy() -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, "This run is busy or not waiting for you.")


@router.post("/v1/reports/{report_id}/analysis-runs", status_code=status.HTTP_201_CREATED)
async def start_analysis(
    report_id: uuid.UUID,
    body: AnalysisStartIn,
    principal: PrincipalDep,
    db: DbDep,
    agent: AgentDep,
) -> AgentRunOut:
    await enforce(db, "agent", str(principal.workspace_id))
    await _report_exists(db, principal, report_id)
    thread_id = await run_in_threadpool(
        repo.create_agent_thread, db.engine, principal.workspace_id, report_id, "analyze"
    )

    def run() -> RunView:
        return agent.start_analysis(
            principal.workspace_id,
            report_id,
            thread_id,
            wants_covers=body.wants_covers,
            wants_rewrite=body.wants_rewrite,
        )

    view = await run_in_threadpool(_drive, db, thread_id, run)
    return _out(agent, view, report_id)


@router.get("/v1/reports/{report_id}/agent-runs")
async def list_runs(
    report_id: uuid.UUID, principal: PrincipalDep, db: DbDep
) -> list[AgentThreadOut]:
    await _report_exists(db, principal, report_id)
    rows = await run_in_threadpool(
        repo.list_agent_threads, db.engine, principal.workspace_id, report_id
    )
    return [AgentThreadOut.model_validate(row, from_attributes=True) for row in rows]


@router.get("/v1/agent-runs/{thread_id}")
async def get_run(
    thread_id: uuid.UUID, principal: PrincipalDep, db: DbDep, agent: AgentDep
) -> AgentRunOut:
    row = await run_in_threadpool(_thread, db, principal, thread_id)
    view = await run_in_threadpool(agent.view, row.kind, thread_id)  # type: ignore[arg-type]
    return _out(agent, view, row.report_id)


@router.post("/v1/agent-runs/{thread_id}/resume")
async def resume_run(
    thread_id: uuid.UUID, body: ResumeIn, principal: PrincipalDep, db: DbDep, agent: AgentDep
) -> AgentRunOut:
    await enforce(db, "agent", str(principal.workspace_id))
    row = await run_in_threadpool(_thread, db, principal, thread_id)
    if row.kind != "analyze":
        raise _busy()
    claimed = await run_in_threadpool(
        repo.claim_agent_thread, db.engine, principal.workspace_id, thread_id, "interrupted"
    )
    if not claimed:
        raise _busy()
    value: dict[str, Any] = body.model_dump(exclude_none=True)
    try:
        view = await run_in_threadpool(
            _drive, db, thread_id, lambda: agent.resume(thread_id, value)
        )
    except AgentError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return _out(agent, view, row.report_id)


@router.post("/v1/reports/{report_id}/chat")
async def chat(
    report_id: uuid.UUID, body: ChatIn, principal: PrincipalDep, db: DbDep, agent: AgentDep
) -> AgentRunOut:
    await enforce(db, "agent", str(principal.workspace_id))
    await _report_exists(db, principal, report_id)
    if body.thread_id is None:
        thread_id = await run_in_threadpool(
            repo.create_agent_thread, db.engine, principal.workspace_id, report_id, "chat"
        )
    else:
        thread_id = body.thread_id
        row = await run_in_threadpool(_thread, db, principal, thread_id)
        if row.kind != "chat" or row.report_id != report_id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "No such chat on this report.")
        claimed = await run_in_threadpool(
            repo.claim_agent_thread, db.engine, principal.workspace_id, thread_id, "done"
        )
        if not claimed:
            raise _busy()

    def run() -> RunView:
        return agent.chat(principal.workspace_id, report_id, thread_id, body.question)

    try:
        view = await run_in_threadpool(_drive, db, thread_id, run)
    except AgentError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return _out(agent, view, report_id)
