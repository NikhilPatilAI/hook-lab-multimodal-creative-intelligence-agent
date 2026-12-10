"""M8 DoD, second half: a run paused at an interrupt resumes after the process restarts.

"Restart" here is a new checkpointer pool and a new AgentService over the same database, with
nothing carried over in memory: the state can only come from Postgres.
"""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from sqlalchemy import Engine, text
from tests.integration.helpers import make_workspace

from hooklab_core.agent.checkpoint import PgCheckpointer
from hooklab_core.agent.gateway import PgAudit, ToolGateway
from hooklab_core.agent.graph import AgentService
from hooklab_core.agent.llm import Budgets, LlmService, NullModel, PgLedger
from hooklab_core.agent.scenarios import SyntheticScore, load_base_report, scenario_report
from hooklab_core.agent.sources import MemoryReportSource, StoredReport
from hooklab_core.agent.tools import ToolContext
from hooklab_core.scoring import NoModelScorer

pytestmark = pytest.mark.integration

BASE = Path(__file__).resolve().parents[2] / "evals" / "agent_scenarios" / "base_report.json"
OOD = SyntheticScore(
    hold_rate_5s=60.0, interval_90=(52.0, 68.0), percentile=60.0, out_of_distribution=True
)


def _schema(engine: Engine) -> str:
    with engine.connect() as conn:
        return str(conn.execute(text("SELECT current_schema()")).scalar_one())


def _service(
    engine: Engine, source: MemoryReportSource, checkpointer: PgCheckpointer
) -> AgentService:
    audit = PgAudit(engine)

    def make_gateway(workspace_id: uuid.UUID, run_id: str) -> ToolGateway:
        ctx = ToolContext(workspace_id=workspace_id, reports=source, scorer=NoModelScorer())
        return ToolGateway(ctx, audit, caller="agent", run_id=run_id)

    llm = LlmService(NullModel(), PgLedger(engine), budgets=Budgets(5.0, 500.0), usd_inr=85.0)
    return AgentService(make_gateway, llm, checkpointer.saver)


def test_interrupt_survives_a_restart(pg_engine: Engine, database_url: str) -> None:
    ws = make_workspace(pg_engine)
    report_id = uuid.uuid4()
    source = MemoryReportSource()
    source.add(
        ws, StoredReport(report_id, uuid.uuid4(), scenario_report(load_base_report(BASE), OOD))
    )
    schema = _schema(pg_engine)
    thread = uuid.uuid4()

    first = PgCheckpointer(database_url, schema=schema)
    try:
        paused = _service(pg_engine, source, first).start_analysis(ws, report_id, thread)
    finally:
        first.close()
    assert paused.status == "interrupted"
    assert paused.interrupt is not None
    assert paused.interrupt["type"] == "question"

    second = PgCheckpointer(database_url, schema=schema)
    try:
        service = _service(pg_engine, source, second)
        seen = service.view("analyze", thread)
        assert seen.status == "interrupted"
        assert seen.interrupt == paused.interrupt
        done = service.resume(thread, {"answer": "Street food reel for Mumbai students."})
    finally:
        second.close()
    assert done.status == "done"
    assert done.result is not None
    assert done.result["context"] == "Street food reel for Mumbai students."
    assert done.result["route"] == "compose_report"
    assert done.result["score"]["out_of_distribution"] is True
    assert any(e.get("kind") == "resume" for e in done.trace)


def test_chat_history_survives_a_restart(pg_engine: Engine, database_url: str) -> None:
    ws = make_workspace(pg_engine)
    report_id = uuid.uuid4()
    source = MemoryReportSource()
    source.add(ws, StoredReport(report_id, uuid.uuid4(), load_base_report(BASE)))
    schema = _schema(pg_engine)
    thread = uuid.uuid4()
    for question, turns in (("Why do viewers leave?", 2), ("Is my caption readable?", 4)):
        checkpointer = PgCheckpointer(database_url, schema=schema)
        try:
            view = _service(pg_engine, source, checkpointer).chat(ws, report_id, thread, question)
        finally:
            checkpointer.close()
        assert len(view.history) == turns
        assert view.result is not None
        assert view.result["source"] == "template"
