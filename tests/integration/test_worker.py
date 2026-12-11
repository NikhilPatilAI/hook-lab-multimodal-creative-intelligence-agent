"""A worker takes a queued upload to a stored Hook X-Ray report, with fast stub engines.

The real engines run in the end to end check of M4 (README), not here.
"""

from __future__ import annotations

import shutil
import threading
import time
import uuid
from pathlib import Path

import pytest
from sqlalchemy import Engine, func, select, update

from hooklab_core.config import Settings
from hooklab_core.db import repo
from hooklab_core.db.tables import jobs, reports
from hooklab_core.jobs import AnalysisRunner
from hooklab_core.perception.pipeline import Engines, file_sha256
from hooklab_core.queue import ClaimedJob, Queue
from hooklab_core.report import Report
from hooklab_core.scoring import NoModelScorer
from hooklab_core.storage import LocalStorage, video_key
from hooklab_core.synth.fixtures import FIXTURES, render_fixture
from hooklab_worker.main import Worker, build_worker

from .helpers import StubAsr, StubOcr, make_workspace

pytestmark = [pytest.mark.integration, pytest.mark.media]


@pytest.fixture(scope="module")
def clip(tmp_path_factory: pytest.TempPathFactory) -> Path:
    spec = next(f for f in FIXTURES if f.name == "slow_start")
    return render_fixture(spec, tmp_path_factory.mktemp("fx"), tts=None).path


@pytest.fixture
def setup(
    pg_engine: Engine, tmp_path: Path
) -> tuple[Worker, AnalysisRunner, LocalStorage, uuid.UUID]:
    settings = Settings(
        cache_dir=tmp_path / "cache",
        storage_dir=tmp_path / "storage",
        allow_model_downloads=False,
        job_backoff_base_s=10.0,
    )
    queue = Queue(pg_engine, max_attempts=3, backoff_base_s=10.0)
    storage = LocalStorage(settings.storage_dir)
    runner = AnalysisRunner(
        engine=pg_engine,
        storage=storage,
        settings=settings,
        engines=Engines(asr=StubAsr(), ocr=StubOcr(), faces=None),
        scorer=NoModelScorer(),
        queue=queue,
    )
    worker = Worker(runner, worker_id="test-worker", poll_s=0.05, heartbeat_s=0.2)
    return worker, runner, storage, make_workspace(pg_engine)


def _upload(engine: Engine, storage: LocalStorage, ws: uuid.UUID, src: Path) -> uuid.UUID:
    sha = file_sha256(src)
    key = video_key(sha, src.suffix)
    storage.put_file(key, src)
    video_id, _ = repo.upsert_video(
        engine,
        ws,
        sha256=sha,
        filename="my hook.mp4",
        size_bytes=src.stat().st_size,
        duration_s=9.0,
        storage_key=key,
    )
    return video_id


def _job(engine: Engine, job_id: uuid.UUID) -> repo.JobView:
    with engine.connect() as conn:
        ws = conn.execute(select(jobs.c.workspace_id).where(jobs.c.id == job_id)).scalar_one()
    view = repo.get_job(engine, ws, job_id)
    assert view is not None
    return view


def test_upload_to_report_then_a_reupload_hits_the_cache(
    setup: tuple[Worker, AnalysisRunner, LocalStorage, uuid.UUID], clip: Path
) -> None:
    worker, runner, storage, ws = setup
    video_id = _upload(runner.engine, storage, ws, clip)
    first_job = runner.queue.enqueue(ws, video_id)
    assert worker.run_once()
    first = _job(runner.engine, first_job)
    assert first.status == "succeeded", first.last_error
    assert first.report_id is not None
    row = repo.get_report(runner.engine, ws, first.report_id)
    assert row is not None
    payload = row.payload
    assert payload is not None
    report = Report.model_validate(payload)
    assert report.score.status == "unavailable"
    assert report.timeline.video.filename == "my hook.mp4"
    stages = [e.stage for e in runner.queue.events(first_job)]
    assert {"validate", "normalize", "visual", "keyframes", "asr", "score"} <= set(stages)
    assert runner.queue.events(first_job)[-1].status == "succeeded"

    ocr = runner.engines.ocr
    assert isinstance(ocr, StubOcr)
    calls = ocr.calls
    same_video, created = repo.upsert_video(
        runner.engine,
        ws,
        sha256=file_sha256(clip),
        filename="again.mp4",
        size_bytes=1,
        duration_s=9.0,
        storage_key="x",
    )
    assert (same_video, created) == (video_id, False)
    second_job = runner.queue.enqueue(ws, video_id)
    assert worker.run_once()
    second = _job(runner.engine, second_job)
    assert second.status == "succeeded"
    assert second.report_id is not None
    again_row = repo.get_report(runner.engine, ws, second.report_id)
    assert again_row is not None
    again = Report.model_validate(again_row.payload)
    cached = {s.name for s in again.timeline.stages if s.cached}
    assert {"visual", "audio", "keyframes", "asr"} <= cached
    assert ocr.calls == calls
    assert again.timeline.windows == report.timeline.windows
    assert not worker.run_once(), "the queue is empty"


def test_an_empty_library_never_loads_the_text_model(
    setup: tuple[Worker, AnalysisRunner, LocalStorage, uuid.UUID], clip: Path
) -> None:
    # The similar-examples model costs about 850 MB of memory; with nothing to search it must
    # stay unloaded, or the worker no longer fits a small Docker host.
    worker, runner, storage, ws = setup
    loads: list[int] = []

    def factory() -> None:
        loads.append(1)

    runner.embedder = factory
    job_id = runner.queue.enqueue(ws, _upload(runner.engine, storage, ws, clip))
    assert worker.run_once()
    assert _job(runner.engine, job_id).status == "succeeded"
    assert loads == []


def test_a_file_that_is_not_a_video_fails_without_retries(
    setup: tuple[Worker, AnalysisRunner, LocalStorage, uuid.UUID], tmp_path: Path
) -> None:
    worker, runner, storage, ws = setup
    fake = tmp_path / "fake.mp4"
    fake.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 4096)
    job_id = runner.queue.enqueue(ws, _upload(runner.engine, storage, ws, fake))
    assert worker.run_once()
    view = _job(runner.engine, job_id)
    assert view.status == "failed"
    assert view.attempts == 1
    assert view.last_error


class ExplodingRunner(AnalysisRunner):
    def analyse(self, job: ClaimedJob) -> Report:
        raise ConnectionError("database went away")


def test_an_unexpected_error_is_retried_later(
    setup: tuple[Worker, AnalysisRunner, LocalStorage, uuid.UUID], clip: Path
) -> None:
    _, runner, storage, ws = setup
    exploding = ExplodingRunner(**{f: getattr(runner, f) for f in runner.__dataclass_fields__})
    worker = Worker(exploding, worker_id="test-worker", poll_s=0.05, heartbeat_s=0.2)
    job_id = runner.queue.enqueue(ws, _upload(runner.engine, storage, ws, clip))
    assert worker.run_once()
    view = _job(runner.engine, job_id)
    assert view.status == "queued"
    assert "ConnectionError" in (view.last_error or "")


class LockLosingRunner(AnalysisRunner):
    def analyse(self, job: ClaimedJob) -> Report:
        report = super().analyse(job)
        with self.engine.begin() as conn:
            conn.execute(update(jobs).where(jobs.c.id == job.id).values(locked_by="someone-else"))
        return report


def test_a_worker_that_lost_its_job_discards_the_result(
    setup: tuple[Worker, AnalysisRunner, LocalStorage, uuid.UUID], clip: Path
) -> None:
    _, runner, storage, ws = setup
    losing = LockLosingRunner(**{f: getattr(runner, f) for f in runner.__dataclass_fields__})
    worker = Worker(losing, worker_id="test-worker", poll_s=0.05, heartbeat_s=0.2)
    job_id = runner.queue.enqueue(ws, _upload(runner.engine, storage, ws, clip))
    assert worker.run_once()
    assert _job(runner.engine, job_id).status == "running"
    with runner.engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(reports)).scalar_one() == 0


def test_run_forever_returns_once_stopped(
    setup: tuple[Worker, AnalysisRunner, LocalStorage, uuid.UUID],
) -> None:
    worker, *_ = setup
    worker.stop.set()
    worker.run_forever()


def test_storage_copy_is_independent_of_the_source(
    setup: tuple[Worker, AnalysisRunner, LocalStorage, uuid.UUID], clip: Path, tmp_path: Path
) -> None:
    _, runner, storage, ws = setup
    copy = tmp_path / "copy.mp4"
    shutil.copyfile(clip, copy)
    video_id = _upload(runner.engine, storage, ws, copy)
    copy.unlink()
    video = repo.get_video(runner.engine, ws, video_id)
    assert video is not None
    assert storage.exists(video.storage_key)


def test_run_forever_works_through_the_queue_until_stopped(
    setup: tuple[Worker, AnalysisRunner, LocalStorage, uuid.UUID], clip: Path
) -> None:
    worker, runner, storage, ws = setup
    job_id = runner.queue.enqueue(ws, _upload(runner.engine, storage, ws, clip))
    thread = threading.Thread(target=worker.run_forever)
    thread.start()
    try:
        deadline = time.monotonic() + 120
        while _job(runner.engine, job_id).status != "succeeded" and time.monotonic() < deadline:
            time.sleep(0.1)
    finally:
        worker.stop.set()
        thread.join(timeout=30)
    assert not thread.is_alive()
    assert _job(runner.engine, job_id).status == "succeeded"


def test_the_worker_refuses_to_start_without_a_database() -> None:
    with pytest.raises(SystemExit, match="HOOKLAB_DATABASE_URL"):
        build_worker(Settings(database_url=None))
