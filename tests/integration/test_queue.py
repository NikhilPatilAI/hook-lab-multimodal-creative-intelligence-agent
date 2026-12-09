"""The Postgres job queue: claims, retries with backoff, dead letter, lost locks, the reaper."""

from __future__ import annotations

import threading
import uuid

import pytest
from sqlalchemy import Engine, select, text, update

from hooklab_core.db.tables import jobs
from hooklab_core.queue import Queue

from .helpers import make_video, make_workspace

pytestmark = pytest.mark.integration


@pytest.fixture
def queue(pg_engine: Engine) -> Queue:
    return Queue(pg_engine, max_attempts=3, backoff_base_s=10.0, backoff_cap_s=600.0)


@pytest.fixture
def video(pg_engine: Engine) -> tuple[uuid.UUID, uuid.UUID]:
    ws = make_workspace(pg_engine)
    return ws, make_video(pg_engine, ws)


def _status(engine: Engine, job_id: uuid.UUID) -> str:
    with engine.connect() as conn:
        return str(conn.execute(select(jobs.c.status).where(jobs.c.id == job_id)).scalar_one())


def _make_due(engine: Engine, job_id: uuid.UUID) -> None:
    with engine.begin() as conn:
        conn.execute(
            update(jobs).where(jobs.c.id == job_id).values(run_after=text("now() - interval '1 s'"))
        )


def test_claim_takes_a_job_once(queue: Queue, video: tuple[uuid.UUID, uuid.UUID]) -> None:
    job_id = queue.enqueue(*video)
    claimed = queue.claim("w1")
    assert claimed is not None
    assert claimed.id == job_id
    assert claimed.attempts == 1
    assert claimed.workspace_id == video[0]
    assert queue.claim("w2") is None
    assert _status(queue.engine, job_id) == "running"


def test_concurrent_workers_never_share_a_job(
    queue: Queue, pg_engine: Engine, video: tuple[uuid.UUID, uuid.UUID]
) -> None:
    ws, _ = video
    expected = {queue.enqueue(ws, make_video(pg_engine, ws, f"v{i}")) for i in range(8)}
    seen: list[uuid.UUID] = []
    lock = threading.Lock()

    def work(name: str) -> None:
        while (job := queue.claim(name)) is not None:
            with lock:
                seen.append(job.id)

    threads = [threading.Thread(target=work, args=(f"w{i}",)) for i in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert sorted(seen) == sorted(expected)


def test_retryable_failure_backs_off_then_retries(
    queue: Queue, video: tuple[uuid.UUID, uuid.UUID]
) -> None:
    job_id = queue.enqueue(*video)
    assert queue.claim("w1") is not None
    assert queue.fail(job_id, "w1", "db hiccup", retryable=True) == "queued"
    assert queue.claim("w1") is None, "not due until the backoff has passed"
    with queue.engine.connect() as conn:
        delay = conn.execute(
            text("SELECT extract(epoch FROM run_after - now()) FROM jobs WHERE id = :id"),
            {"id": job_id},
        ).scalar_one()
    assert 8.0 < float(delay) <= 10.5
    _make_due(queue.engine, job_id)
    again = queue.claim("w1")
    assert again is not None
    assert again.attempts == 2


def test_retries_run_out_into_the_dead_letter(
    queue: Queue, video: tuple[uuid.UUID, uuid.UUID]
) -> None:
    job_id = queue.enqueue(*video)
    statuses = []
    for _ in range(3):
        _make_due(queue.engine, job_id)
        assert queue.claim("w1") is not None
        statuses.append(queue.fail(job_id, "w1", "boom", retryable=True))
    assert statuses == ["queued", "queued", "dead"]
    assert queue.claim("w1") is None


def test_permanent_failure_is_never_retried(
    queue: Queue, video: tuple[uuid.UUID, uuid.UUID]
) -> None:
    job_id = queue.enqueue(*video)
    assert queue.claim("w1") is not None
    assert queue.fail(job_id, "w1", "not a video", retryable=False) == "failed"
    _make_due(queue.engine, job_id)
    assert queue.claim("w1") is None


def test_a_worker_that_lost_its_lock_cannot_write(
    queue: Queue, video: tuple[uuid.UUID, uuid.UUID]
) -> None:
    job_id = queue.enqueue(*video)
    assert queue.claim("w1") is not None
    report_id = uuid.uuid4()
    assert not queue.heartbeat(job_id, "w2")
    assert not queue.succeed(job_id, "w2", report_id)
    assert queue.fail(job_id, "w2", "x", retryable=True) is None
    assert queue.heartbeat(job_id, "w1")
    assert queue.succeed(job_id, "w1", report_id)
    with queue.engine.connect() as conn:
        row = conn.execute(select(jobs.c.status, jobs.c.report_id).where(jobs.c.id == job_id)).one()
    assert tuple(row) == ("succeeded", report_id)
    assert not queue.succeed(job_id, "w1", report_id), "a finished job stays finished"


def test_reaper_requeues_stale_jobs_and_buries_exhausted_ones(
    queue: Queue, pg_engine: Engine, video: tuple[uuid.UUID, uuid.UUID]
) -> None:
    ws, vid = video
    fresh = queue.enqueue(ws, vid)
    stale = queue.enqueue(ws, make_video(pg_engine, ws, "stale"))
    exhausted = queue.enqueue(ws, make_video(pg_engine, ws, "exhausted"))
    for _ in range(3):
        assert queue.claim("w1") is not None
    with pg_engine.begin() as conn:
        conn.execute(
            update(jobs)
            .where(jobs.c.id.in_([stale, exhausted]))
            .values(heartbeat_at=text("now() - interval '10 minutes'"))
        )
        conn.execute(update(jobs).where(jobs.c.id == exhausted).values(attempts=3))
    assert queue.reap(stale_after_s=120.0) == 2
    assert _status(pg_engine, fresh) == "running"
    assert _status(pg_engine, stale) == "queued"
    assert _status(pg_engine, exhausted) == "dead"
    assert not queue.succeed(stale, "w1", uuid.uuid4()), "the old worker lost the job"
    assert [e.stage for e in queue.events(stale)][-1] == "reaper"


def test_events_are_ordered_and_resumable(queue: Queue, video: tuple[uuid.UUID, uuid.UUID]) -> None:
    job_id = queue.enqueue(*video)
    queue.add_event(job_id, "validate", "ok")
    queue.add_event(job_id, "normalize", "ok", "720p proxy")
    events = queue.events(job_id)
    assert [(e.stage, e.status) for e in events] == [
        ("job", "queued"),
        ("validate", "ok"),
        ("normalize", "ok"),
    ]
    assert events[2].detail == "720p proxy"
    later = queue.events(job_id, after_id=events[0].id)
    assert [e.stage for e in later] == ["validate", "normalize"]
