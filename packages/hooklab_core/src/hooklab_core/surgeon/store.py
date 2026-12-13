"""Hook Surgeon runs in Postgres: a run is created with its queue job in one transaction (a
worker can never claim a job whose run is not there yet), and every read is scoped to a
workspace."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from sqlalchemy import Connection, Engine, Select, insert, select, update
from sqlalchemy.orm import aliased

from hooklab_core.billing import quota
from hooklab_core.db.tables import job_events, jobs, surgeon_runs

SEARCH_KIND: Final = "surgeon"
EXPORT_KIND: Final = "surgeon_export"


@dataclass(frozen=True, slots=True)
class SurgeonRunRow:
    id: uuid.UUID
    workspace_id: uuid.UUID
    report_id: uuid.UUID
    video_id: uuid.UUID
    job_id: uuid.UUID
    result: dict[str, Any] | None
    export_variant: str | None
    export_job_id: uuid.UUID | None
    export_key: str | None
    cold_open_phrase: str | None
    caption_fixes: dict[str, str] | None
    created_at: datetime
    job_status: str
    job_error: str | None
    export_status: str | None
    export_error: str | None


def _enqueue(
    conn: Connection, workspace_id: uuid.UUID, video_id: uuid.UUID, kind: str, attempts: int
) -> uuid.UUID:
    job_id: uuid.UUID = conn.execute(
        insert(jobs)
        .values(workspace_id=workspace_id, video_id=video_id, kind=kind, max_attempts=attempts)
        .returning(jobs.c.id)
    ).scalar_one()
    conn.execute(insert(job_events).values(job_id=job_id, stage="job", status="queued"))
    return job_id


def create_run(
    engine: Engine,
    *,
    workspace_id: uuid.UUID,
    report_id: uuid.UUID,
    video_id: uuid.UUID,
    max_attempts: int = 2,
    cold_open_phrase: str | None = None,
    caption_fixes: dict[int, str] | None = None,
) -> tuple[uuid.UUID, uuid.UUID]:
    with engine.begin() as conn:
        quota.reserve(conn, workspace_id, "surgeon_runs")  # raises QuotaExceeded at the limit
        job_id = _enqueue(conn, workspace_id, video_id, SEARCH_KIND, max_attempts)
        run_id: uuid.UUID = conn.execute(
            insert(surgeon_runs)
            .values(
                workspace_id=workspace_id,
                report_id=report_id,
                video_id=video_id,
                job_id=job_id,
                cold_open_phrase=cold_open_phrase,
                caption_fixes={str(k): v for k, v in caption_fixes.items()}
                if caption_fixes
                else None,
            )
            .returning(surgeon_runs.c.id)
        ).scalar_one()
    return run_id, job_id


def _select() -> Select[Any]:
    search = aliased(jobs, name="search_job")
    export = aliased(jobs, name="export_job")
    return (
        select(
            surgeon_runs.c.id,
            surgeon_runs.c.workspace_id,
            surgeon_runs.c.report_id,
            surgeon_runs.c.video_id,
            surgeon_runs.c.job_id,
            surgeon_runs.c.result,
            surgeon_runs.c.export_variant,
            surgeon_runs.c.export_job_id,
            surgeon_runs.c.export_key,
            surgeon_runs.c.cold_open_phrase,
            surgeon_runs.c.caption_fixes,
            surgeon_runs.c.created_at,
            search.c.status.label("job_status"),
            search.c.last_error.label("job_error"),
            export.c.status.label("export_status"),
            export.c.last_error.label("export_error"),
        )
        .join(search, search.c.id == surgeon_runs.c.job_id)
        .outerjoin(export, export.c.id == surgeon_runs.c.export_job_id)
    )


def _row(row: Any) -> SurgeonRunRow | None:
    if row is None:
        return None
    data = dict(row._mapping)
    data["result"] = None if data["result"] is None else dict(data["result"])
    return SurgeonRunRow(**data)


def get_run(engine: Engine, workspace_id: uuid.UUID, run_id: uuid.UUID) -> SurgeonRunRow | None:
    with engine.connect() as conn:
        row = conn.execute(
            _select().where(
                surgeon_runs.c.id == run_id, surgeon_runs.c.workspace_id == workspace_id
            )
        ).one_or_none()
    return _row(row)


def latest_run(
    engine: Engine, workspace_id: uuid.UUID, report_id: uuid.UUID
) -> SurgeonRunRow | None:
    with engine.connect() as conn:
        row = conn.execute(
            _select()
            .where(
                surgeon_runs.c.report_id == report_id,
                surgeon_runs.c.workspace_id == workspace_id,
            )
            .order_by(surgeon_runs.c.created_at.desc())
            .limit(1)
        ).one_or_none()
    return _row(row)


def latest_result(
    engine: Engine, workspace_id: uuid.UUID, report_id: uuid.UUID
) -> dict[str, Any] | None:
    """The newest finished result on a report in this workspace, for the agent's tools."""
    with engine.connect() as conn:
        value = conn.execute(
            select(surgeon_runs.c.result)
            .where(
                surgeon_runs.c.report_id == report_id,
                surgeon_runs.c.workspace_id == workspace_id,
                surgeon_runs.c.result.is_not(None),
            )
            .order_by(surgeon_runs.c.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
    return dict(value) if value is not None else None


def run_for_job(engine: Engine, workspace_id: uuid.UUID, job_id: uuid.UUID) -> SurgeonRunRow | None:
    """The run a claimed search or export job belongs to."""
    with engine.connect() as conn:
        row = conn.execute(
            _select().where(
                surgeon_runs.c.workspace_id == workspace_id,
                (surgeon_runs.c.job_id == job_id) | (surgeon_runs.c.export_job_id == job_id),
            )
        ).one_or_none()
    return _row(row)


def save_result(conn: Connection, run_id: uuid.UUID, result: dict[str, Any]) -> None:
    conn.execute(update(surgeon_runs).where(surgeon_runs.c.id == run_id).values(result=result))


def request_export(
    engine: Engine,
    *,
    workspace_id: uuid.UUID,
    run: SurgeonRunRow,
    variant_id: str,
    max_attempts: int = 2,
) -> uuid.UUID:
    with engine.begin() as conn:
        job_id = _enqueue(conn, workspace_id, run.video_id, EXPORT_KIND, max_attempts)
        conn.execute(
            update(surgeon_runs)
            .where(surgeon_runs.c.id == run.id, surgeon_runs.c.workspace_id == workspace_id)
            .values(export_variant=variant_id, export_job_id=job_id, export_key=None)
        )
    return job_id


def save_export(conn: Connection, run_id: uuid.UUID, key: str) -> None:
    conn.execute(update(surgeon_runs).where(surgeon_runs.c.id == run_id).values(export_key=key))


def run_key(run_id: uuid.UUID, name: str) -> str:
    """Where a run's proxy or export file lives in storage."""
    return f"surgeon/{run_id}/{name}"


def last_event(engine: Engine, job_id: uuid.UUID) -> str | None:
    """The newest progress line of a job, for the UI while a search runs."""
    with engine.connect() as conn:
        row = conn.execute(
            select(job_events.c.stage, job_events.c.detail)
            .where(job_events.c.job_id == job_id)
            .order_by(job_events.c.id.desc())
            .limit(1)
        ).one_or_none()
    if row is None:
        return None
    return str(row.detail or row.stage)
