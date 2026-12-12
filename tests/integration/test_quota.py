"""Quotas are enforced in Postgres: counted per India-time month, atomic under parallel uploads,
and failed or cancelled analyses give the quota back."""

from __future__ import annotations

import json
import threading
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine, select, update

from hooklab_core.billing.quota import QuotaExceeded, set_plan, usage_counts, workspace_plan
from hooklab_core.db import repo
from hooklab_core.db.tables import jobs
from hooklab_core.queue import Queue
from hooklab_core.report import Report
from hooklab_core.surgeon import store as surgeon_store

from .helpers import make_video, make_workspace

pytestmark = pytest.mark.integration

BASE = Path(__file__).resolve().parents[2] / "evals" / "agent_scenarios" / "base_report.json"


@pytest.fixture
def queue(pg_engine: Engine) -> Queue:
    return Queue(pg_engine, max_attempts=3, backoff_base_s=10.0, backoff_cap_s=600.0)


def test_a_free_workspace_gets_five_analyses_then_402(pg_engine: Engine, queue: Queue) -> None:
    ws = make_workspace(pg_engine)
    assert workspace_plan(pg_engine, ws).name == "free"
    for i in range(5):
        queue.enqueue_analysis(ws, make_video(pg_engine, ws, f"v{i}"))
    with pytest.raises(QuotaExceeded) as info:
        queue.enqueue_analysis(ws, make_video(pg_engine, ws, "v5"))
    assert info.value.limit == 5
    assert info.value.metric == "analyses"
    assert info.value.resets_at > datetime.now(UTC)
    assert usage_counts(pg_engine, ws)["analyses"] == 5


def test_failed_and_cancelled_analyses_give_the_quota_back(pg_engine: Engine, queue: Queue) -> None:
    ws = make_workspace(pg_engine)
    ids = [queue.enqueue_analysis(ws, make_video(pg_engine, ws, f"v{i}")) for i in range(5)]
    with pg_engine.begin() as conn:
        conn.execute(update(jobs).where(jobs.c.id == ids[0]).values(status="failed"))
        conn.execute(update(jobs).where(jobs.c.id == ids[1]).values(status="dead"))
    assert queue.cancel(ws, ids[2]) == "cancelled"
    assert usage_counts(pg_engine, ws)["analyses"] == 2
    for i in range(3):
        queue.enqueue_analysis(ws, make_video(pg_engine, ws, f"w{i}"))
    with pytest.raises(QuotaExceeded):
        queue.enqueue_analysis(ws, make_video(pg_engine, ws, "w3"))


def test_last_months_analyses_do_not_count(pg_engine: Engine, queue: Queue) -> None:
    ws = make_workspace(pg_engine)
    old = [queue.enqueue_analysis(ws, make_video(pg_engine, ws, f"v{i}")) for i in range(5)]
    with pg_engine.begin() as conn:
        conn.execute(
            update(jobs)
            .where(jobs.c.id.in_(old))
            .values(created_at=datetime.now(UTC) - timedelta(days=40))
        )
    queue.enqueue_analysis(ws, make_video(pg_engine, ws, "new"))
    assert usage_counts(pg_engine, ws)["analyses"] == 1


def test_parallel_uploads_cannot_overshoot_the_quota(pg_engine: Engine, queue: Queue) -> None:
    ws = make_workspace(pg_engine)
    videos = [make_video(pg_engine, ws, f"p{i}") for i in range(12)]
    ok: list[uuid.UUID] = []
    refused: list[int] = []
    lock = threading.Lock()
    barrier = threading.Barrier(len(videos))

    def go(video_id: uuid.UUID) -> None:
        barrier.wait()
        try:
            job = queue.enqueue_analysis(ws, video_id)
        except QuotaExceeded:
            with lock:
                refused.append(1)
        else:
            with lock:
                ok.append(job)

    threads = [threading.Thread(target=go, args=(v,)) for v in videos]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(ok) == 5
    assert len(refused) == 7


def test_a_paid_plan_raises_the_limit(pg_engine: Engine, queue: Queue) -> None:
    ws = make_workspace(pg_engine)
    set_plan(pg_engine, ws, "creator")
    for i in range(6):
        queue.enqueue_analysis(ws, make_video(pg_engine, ws, f"v{i}"))
    assert usage_counts(pg_engine, ws)["analyses"] == 6


def test_cancel_stops_a_queued_job_and_a_running_one_loses_its_lock(
    pg_engine: Engine, queue: Queue
) -> None:
    ws = make_workspace(pg_engine)
    queued = queue.enqueue_analysis(ws, make_video(pg_engine, ws, "a"))
    assert queue.cancel(ws, queued) == "cancelled"
    assert queue.claim("w1") is None  # a cancelled job is never claimed

    running = queue.enqueue_analysis(ws, make_video(pg_engine, ws, "b"))
    job = queue.claim("w1")
    assert job is not None
    assert job.id == running
    assert queue.cancel(ws, running) == "cancelled"
    assert queue.heartbeat(running, "w1") is False
    assert queue.succeed(running, "w1", uuid.uuid4()) is False  # the result is discarded
    with pg_engine.connect() as conn:
        status = conn.execute(select(jobs.c.status).where(jobs.c.id == running)).scalar_one()
    assert status == "cancelled"


def test_cancel_is_scoped_and_leaves_finished_jobs_alone(pg_engine: Engine, queue: Queue) -> None:
    ws, other = make_workspace(pg_engine), make_workspace(pg_engine, "other")
    job = queue.enqueue_analysis(ws, make_video(pg_engine, ws, "a"))
    assert queue.cancel(other, job) is None
    with pg_engine.begin() as conn:
        conn.execute(update(jobs).where(jobs.c.id == job).values(status="succeeded"))
    assert queue.cancel(ws, job) == "succeeded"


def test_a_free_workspace_gets_three_surgeon_runs(pg_engine: Engine) -> None:
    ws = make_workspace(pg_engine)
    report = Report.model_validate(json.loads(BASE.read_text(encoding="utf-8")))
    video = make_video(pg_engine, ws)
    job = Queue(pg_engine).enqueue(ws, video)
    with pg_engine.begin() as conn:
        rid = repo.insert_report(conn, workspace_id=ws, video_id=video, job_id=job, report=report)
    for _ in range(3):
        surgeon_store.create_run(pg_engine, workspace_id=ws, report_id=rid, video_id=video)
    assert usage_counts(pg_engine, ws)["surgeon_runs"] == 3
    with pytest.raises(QuotaExceeded) as info:
        surgeon_store.create_run(pg_engine, workspace_id=ws, report_id=rid, video_id=video)
    assert info.value.metric == "surgeon_runs"
    assert "Hook Surgeon runs" in str(info.value)
