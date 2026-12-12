"""Job status and live progress over Server-Sent Events."""

from __future__ import annotations

import time
import uuid
from collections.abc import AsyncIterable
from typing import Annotated, Final

import anyio
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.sse import EventSourceResponse, ServerSentEvent

from hooklab_api.schemas import CancelOut, DoneEventOut, JobOut, StageEventOut
from hooklab_api.security import PrincipalDep
from hooklab_api.state import DbDep
from hooklab_core.db import repo
from hooklab_core.db.tables import TERMINAL_STATUSES

router = APIRouter(tags=["jobs"])

POLL_S: Final = 0.5
MAX_STREAM_S: Final = 15 * 60


async def owned_job(job_id: uuid.UUID, principal: PrincipalDep, db: DbDep) -> repo.JobView:
    job = await run_in_threadpool(repo.get_job, db.engine, principal.workspace_id, job_id)
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such job.")
    return job


OwnedJob = Annotated[repo.JobView, Depends(owned_job)]


def _job_out(job: repo.JobView) -> JobOut:
    return JobOut(
        id=job.id,
        video_id=job.video_id,
        kind=job.kind,
        status=job.status,  # type: ignore[arg-type]
        attempts=job.attempts,
        max_attempts=job.max_attempts,
        error=job.last_error,
        report_id=job.report_id,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


@router.get("/v1/jobs/{job_id}")
async def get_job(job: OwnedJob) -> JobOut:
    return _job_out(job)


@router.get(
    "/v1/jobs/{job_id}/events",
    response_class=EventSourceResponse,
    description=(
        "Stage by stage progress. Each `stage` event carries an id; reconnect with "
        "`Last-Event-ID` to resume. A final `done` event carries the job's status and report id. "
        "The stream closes after 15 minutes; reconnect to continue."
    ),
)
async def job_events(
    job: OwnedJob,
    principal: PrincipalDep,
    db: DbDep,
    request: Request,
    last_event_id: Annotated[str | None, Header()] = None,
) -> AsyncIterable[ServerSentEvent]:
    after = int(last_event_id) if last_event_id and last_event_id.isdigit() else 0
    deadline = time.monotonic() + MAX_STREAM_S
    while time.monotonic() < deadline:
        current = await run_in_threadpool(repo.get_job, db.engine, principal.workspace_id, job.id)
        if current is None:
            return
        events = await run_in_threadpool(db.queue.events, job.id, after)
        for event in events:
            after = event.id
            yield ServerSentEvent(
                event="stage",
                id=str(event.id),
                data=StageEventOut(
                    stage=event.stage, status=event.status, detail=event.detail, at=event.created_at
                ),
            )
        if current.status in TERMINAL_STATUSES:
            yield ServerSentEvent(
                event="done",
                data=DoneEventOut(
                    status=current.status, report_id=current.report_id, error=current.last_error
                ),
            )
            return
        if await request.is_disconnected():
            return
        await anyio.sleep(POLL_S)


@router.post("/v1/jobs/{job_id}/cancel")
async def cancel_job(job_id: uuid.UUID, principal: PrincipalDep, db: DbDep) -> CancelOut:
    """One step cancel. A queued job stops at once; a running one is dropped at the worker's
    next heartbeat and its result discarded. A cancelled analysis does not count in the quota."""
    result = await run_in_threadpool(db.queue.cancel, principal.workspace_id, job_id)
    if result is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such job.")
    return CancelOut(job_id=job_id, status=result)
