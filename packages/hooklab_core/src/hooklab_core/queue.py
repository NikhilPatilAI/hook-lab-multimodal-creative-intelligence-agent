"""The job queue, in Postgres (non-negotiable 11: no broker).

A worker claims the oldest due job with ``FOR UPDATE SKIP LOCKED``, so two workers never take
the same job. Every write after the claim checks ``locked_by``: a worker whose job was reaped
while it stalled cannot overwrite the new owner's work. Failed jobs retry with exponential
backoff until ``max_attempts``, then land in the ``dead`` state (the dead letter); bad input
goes straight to ``failed``. Progress for the SSE stream is a row per stage in ``job_events``.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from sqlalchemy import ColumnElement, Connection, Engine, insert, select, text, update

from hooklab_core.billing import quota
from hooklab_core.db.tables import job_events, jobs

MAX_ERROR_CHARS: Final = 2000
MAX_DETAIL_CHARS: Final = 500


def backoff_seconds(attempt: int, *, base: float, cap: float) -> float:
    """Delay before retry number ``attempt`` (1 based): base, 2 base, 4 base ... up to cap."""
    if attempt < 1:
        raise ValueError("attempt starts at 1")
    return min(cap, base * 2.0 ** min(attempt - 1, 60))


@dataclass(frozen=True, slots=True)
class ClaimedJob:
    id: uuid.UUID
    workspace_id: uuid.UUID
    video_id: uuid.UUID
    kind: str
    attempts: int
    max_attempts: int


@dataclass(frozen=True, slots=True)
class JobEvent:
    id: int
    stage: str
    status: str
    detail: str
    created_at: datetime


_CLAIM: Final = text(
    """
    UPDATE jobs
       SET status = 'running', attempts = attempts + 1, locked_by = :worker,
           locked_at = now(), heartbeat_at = now(), updated_at = now()
     WHERE id = (
           SELECT id FROM jobs
            WHERE status = 'queued' AND run_after <= now()
            ORDER BY run_after, created_at
            LIMIT 1
              FOR UPDATE SKIP LOCKED)
    RETURNING id, workspace_id, video_id, kind, attempts, max_attempts
    """
)

_REAP: Final = text(
    """
    UPDATE jobs
       SET status = CASE WHEN attempts >= max_attempts THEN 'dead' ELSE 'queued' END,
           locked_by = NULL, locked_at = NULL, heartbeat_at = NULL,
           run_after = now(), updated_at = now(),
           last_error = 'worker stopped sending heartbeats'
     WHERE status = 'running'
       AND heartbeat_at < now() - make_interval(secs => :stale)
    RETURNING id, status
    """
)


class Queue:
    def __init__(
        self,
        engine: Engine,
        *,
        max_attempts: int = 3,
        backoff_base_s: float = 10.0,
        backoff_cap_s: float = 600.0,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        self.engine = engine
        self.max_attempts = max_attempts
        self.backoff_base_s = backoff_base_s
        self.backoff_cap_s = backoff_cap_s

    def enqueue(
        self, workspace_id: uuid.UUID, video_id: uuid.UUID, kind: str = "analyse"
    ) -> uuid.UUID:
        with self.engine.begin() as conn:
            job_id: uuid.UUID = conn.execute(
                insert(jobs)
                .values(
                    workspace_id=workspace_id,
                    video_id=video_id,
                    kind=kind,
                    max_attempts=self.max_attempts,
                )
                .returning(jobs.c.id)
            ).scalar_one()
            conn.execute(insert(job_events).values(job_id=job_id, stage="job", status="queued"))
        return job_id

    def enqueue_analysis(self, workspace_id: uuid.UUID, video_id: uuid.UUID) -> uuid.UUID:
        """Queue an analysis if the workspace's plan has one left this month; raises
        ``QuotaExceeded`` otherwise. The count and the insert share one locked transaction."""
        with self.engine.begin() as conn:
            quota.reserve(conn, workspace_id, "analyses")
            job_id: uuid.UUID = conn.execute(
                insert(jobs)
                .values(
                    workspace_id=workspace_id,
                    video_id=video_id,
                    kind="analyse",
                    max_attempts=self.max_attempts,
                )
                .returning(jobs.c.id)
            ).scalar_one()
            conn.execute(insert(job_events).values(job_id=job_id, stage="job", status="queued"))
        return job_id

    def cancel(self, workspace_id: uuid.UUID, job_id: uuid.UUID) -> str | None:
        """Cancel a queued or running job of this workspace. Returns the job's status after the
        call (``cancelled``, or its finished status when it was already done), or None when the
        workspace has no such job. A running job's worker loses the lock at its next heartbeat
        and its result is discarded."""
        with self.engine.begin() as conn:
            row = conn.execute(
                select(jobs.c.status)
                .where(jobs.c.id == job_id, jobs.c.workspace_id == workspace_id)
                .with_for_update()
            ).one_or_none()
            if row is None:
                return None
            if row[0] not in ("queued", "running"):
                return str(row[0])
            conn.execute(
                update(jobs)
                .where(jobs.c.id == job_id)
                .values(status="cancelled", locked_by=None, updated_at=text("now()"))
            )
            conn.execute(
                insert(job_events).values(
                    job_id=job_id, stage="job", status="cancelled", detail="cancelled by you"
                )
            )
        return "cancelled"

    def claim(self, worker_id: str) -> ClaimedJob | None:
        with self.engine.begin() as conn:
            row = conn.execute(_CLAIM, {"worker": worker_id}).one_or_none()
            if row is None:
                return None
            job = ClaimedJob(*row)
            conn.execute(
                insert(job_events).values(
                    job_id=job.id, stage="job", status="running", detail=f"attempt {job.attempts}"
                )
            )
        return job

    def _owned(self, job_id: uuid.UUID, worker_id: str) -> list[ColumnElement[bool]]:
        return [jobs.c.id == job_id, jobs.c.locked_by == worker_id, jobs.c.status == "running"]

    def heartbeat(self, job_id: uuid.UUID, worker_id: str) -> bool:
        """Keep the lock alive. False means the job was taken away (reaped or finished)."""
        with self.engine.begin() as conn:
            result = conn.execute(
                update(jobs)
                .where(*self._owned(job_id, worker_id))
                .values(heartbeat_at=text("now()"))
            )
        return result.rowcount == 1

    def succeed(self, job_id: uuid.UUID, worker_id: str, report_id: uuid.UUID) -> bool:
        return self.succeed_with(job_id, worker_id, lambda _conn: report_id) is not None

    def succeed_with(
        self, job_id: uuid.UUID, worker_id: str, save: Callable[[Connection], uuid.UUID]
    ) -> uuid.UUID | None:
        """Save the result and mark the job done in one transaction, only while this worker
        still owns the job. Returns the result id, or None (nothing saved) when it lost it."""
        with self.engine.begin() as conn:
            owned = conn.execute(
                select(jobs.c.id).where(*self._owned(job_id, worker_id)).with_for_update()
            ).one_or_none()
            if owned is None:
                return None
            report_id = save(conn)
            conn.execute(
                update(jobs)
                .where(jobs.c.id == job_id)
                .values(
                    status="succeeded",
                    report_id=report_id,
                    locked_by=None,
                    last_error=None,
                    updated_at=text("now()"),
                )
            )
            conn.execute(insert(job_events).values(job_id=job_id, stage="job", status="succeeded"))
        return report_id

    def fail(self, job_id: uuid.UUID, worker_id: str, error: str, *, retryable: bool) -> str | None:
        """Record a failure. Returns the new status (``queued``, ``failed`` or ``dead``), or None
        when this worker no longer owns the job."""
        error = error[:MAX_ERROR_CHARS]
        with self.engine.begin() as conn:
            row = conn.execute(
                select(jobs.c.attempts, jobs.c.max_attempts)
                .where(*self._owned(job_id, worker_id))
                .with_for_update()
            ).one_or_none()
            if row is None:
                return None
            attempts, max_attempts = int(row[0]), int(row[1])
            if not retryable:
                status = "failed"
            elif attempts >= max_attempts:
                status = "dead"
            else:
                status = "queued"
            values: dict[str, object] = {
                "status": status,
                "last_error": error,
                "locked_by": None,
                "updated_at": text("now()"),
            }
            if status == "queued":
                delay = backoff_seconds(attempts, base=self.backoff_base_s, cap=self.backoff_cap_s)
                values["run_after"] = text("now() + make_interval(secs => :delay)").bindparams(
                    delay=delay
                )
            conn.execute(update(jobs).where(jobs.c.id == job_id).values(**values))
            conn.execute(
                insert(job_events).values(
                    job_id=job_id, stage="job", status=status, detail=error[:MAX_DETAIL_CHARS]
                )
            )
        return status

    def reap(self, stale_after_s: float) -> int:
        """Requeue (or bury) running jobs whose worker stopped sending heartbeats."""
        with self.engine.begin() as conn:
            rows = conn.execute(_REAP, {"stale": float(stale_after_s)}).all()
            for job_id, status in rows:
                conn.execute(
                    insert(job_events).values(
                        job_id=job_id,
                        stage="reaper",
                        status=status,
                        detail="worker stopped sending heartbeats",
                    )
                )
        return len(rows)

    def add_event(self, job_id: uuid.UUID, stage: str, status: str, detail: str = "") -> None:
        with self.engine.begin() as conn:
            conn.execute(
                insert(job_events).values(
                    job_id=job_id,
                    stage=stage[:80],
                    status=status[:80],
                    detail=detail[:MAX_DETAIL_CHARS],
                )
            )

    def events(self, job_id: uuid.UUID, after_id: int = 0, limit: int = 500) -> list[JobEvent]:
        with self.engine.connect() as conn:
            rows = conn.execute(
                select(
                    job_events.c.id,
                    job_events.c.stage,
                    job_events.c.status,
                    job_events.c.detail,
                    job_events.c.created_at,
                )
                .where(job_events.c.job_id == job_id, job_events.c.id > after_id)
                .order_by(job_events.c.id)
                .limit(limit)
            ).all()
        return [JobEvent(*row) for row in rows]
