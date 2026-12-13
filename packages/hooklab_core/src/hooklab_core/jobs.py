"""Queue jobs: an analysis (stored upload, perception with the Postgres stage cache, score,
report), a Hook Surgeon search on a report, and the full-resolution export of a chosen variant."""

from __future__ import annotations

import tempfile
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import Connection, Engine

from hooklab_core import caption_store, captions
from hooklab_core.config import Settings
from hooklab_core.db import repo
from hooklab_core.db.stage_cache import PgStageCache
from hooklab_core.media.validate import UploadRejected
from hooklab_core.perception.pipeline import Engines, PerceptionError, perceive
from hooklab_core.perception.schema import Timeline
from hooklab_core.queue import ClaimedJob, Queue
from hooklab_core.report import Report, build_report
from hooklab_core.retrieval.embed import TextEmbedder
from hooklab_core.retrieval.examples import find_examples
from hooklab_core.scoring import Scorer
from hooklab_core.storage import Storage, StorageError
from hooklab_core.surgeon import store as surgeon_store
from hooklab_core.surgeon.edits import Edit
from hooklab_core.surgeon.render import render
from hooklab_core.surgeon.run import SurgeonReport, run_surgeon


class PermanentJobError(RuntimeError):
    """Retrying cannot help: the upload is not a usable video, or it is gone."""


@dataclass
class AnalysisRunner:
    engine: Engine
    storage: Storage
    settings: Settings
    engines: Engines
    scorer: Scorer
    queue: Queue
    # Returns the embedder, or None when it is unavailable (then examples match by words only).
    embedder: Callable[[], TextEmbedder | None] = field(default=lambda: None)

    def analyse(self, job: ClaimedJob) -> Report:
        video = repo.get_video(self.engine, job.workspace_id, job.video_id)
        if video is None:
            raise PermanentJobError("the video was deleted")

        def progress(stage: str, status: str) -> None:
            self.queue.add_event(job.id, stage, status)

        try:
            with self.storage.local_path(video.storage_key) as path:
                timeline = perceive(
                    path,
                    settings=self.settings,
                    engines=self.engines,
                    cache=PgStageCache(self.engine),
                    progress=progress,
                )
        except UploadRejected as exc:
            raise PermanentJobError(f"rejected ({exc.code}): {exc}") from exc
        except PerceptionError as exc:
            raise PermanentJobError(str(exc)) from exc
        except StorageError as exc:
            raise PermanentJobError(f"the stored upload is missing: {exc}") from exc
        timeline = timeline.model_copy(
            update={"video": timeline.video.model_copy(update={"filename": video.filename})}
        )
        report = build_report(timeline, self.scorer)
        self.queue.add_event(job.id, "score", report.score.status, report.score.reason[:200])
        examples = find_examples(
            self.engine,
            timeline,
            self.embedder,
            min_percentile=self.settings.library_min_percentile,
        )
        self.queue.add_event(job.id, "examples", examples.status, examples.reason[:200])
        report = report.model_copy(update={"examples": examples})
        return report

    def process(self, job: ClaimedJob) -> Callable[[Connection], uuid.UUID]:
        """Run one claimed job; return what saves its result in the job's final transaction."""
        if job.kind == "analyse":
            return self.saver(job, self.analyse(job))
        if job.kind == surgeon_store.SEARCH_KIND:
            return self.surgeon(job)
        if job.kind == surgeon_store.EXPORT_KIND:
            return self.export(job)
        raise PermanentJobError(f"unknown job kind {job.kind!r}")

    def _surgeon_inputs(self, job: ClaimedJob) -> tuple[surgeon_store.SurgeonRunRow, str, Timeline]:
        run = surgeon_store.run_for_job(self.engine, job.workspace_id, job.id)
        if run is None:
            raise PermanentJobError("the Hook Surgeon run was deleted")
        video = repo.get_video(self.engine, job.workspace_id, run.video_id)
        report = repo.get_report(self.engine, job.workspace_id, run.report_id)
        if video is None or report is None:
            raise PermanentJobError("the video or its report was deleted")
        timeline = Timeline.model_validate(report.payload["timeline"])
        # Caption review: the creator's dictionary and fixes respell words, never move them.
        terms = caption_store.load_terms(self.engine, job.workspace_id)
        fixes = {int(k): v for k, v in (run.caption_fixes or {}).items() if k.isdigit()}
        return run, video.storage_key, captions.corrected(timeline, terms, fixes)

    def surgeon(self, job: ClaimedJob) -> Callable[[Connection], uuid.UUID]:
        run, key, timeline = self._surgeon_inputs(job)

        def progress(stage: str, status: str) -> None:
            self.queue.add_event(job.id, stage, "running", status[:200])

        with tempfile.TemporaryDirectory(prefix="hooklab-surgeon-run-") as tmp:
            work = Path(tmp)
            try:
                with self.storage.local_path(key) as path:
                    result: SurgeonReport = run_surgeon(
                        path,
                        timeline,
                        engines=self.engines,
                        scorer=self.scorer,
                        workdir=work,
                        margin=self.settings.surgeon_noise_margin,
                        settings=self.settings,
                        cold_open_phrase=run.cold_open_phrase,
                        cache=PgStageCache(self.engine),
                        progress=progress,
                    )
            except StorageError as exc:
                raise PermanentJobError(f"the stored upload is missing: {exc}") from exc
            names = [result.original.file] if result.original and result.original.file else []
            names += [v.file for v in result.variants if v.file]
            for name in names:
                self.storage.put_file(surgeon_store.run_key(run.id, name), work / name)
        self.queue.add_event(job.id, "surgeon", result.status, result.reason[:200])
        payload = result.model_dump(mode="json")

        def save(conn: Connection) -> uuid.UUID:
            surgeon_store.save_result(conn, run.id, payload)
            return run.report_id

        return save

    def export(self, job: ClaimedJob) -> Callable[[Connection], uuid.UUID]:
        run, key, timeline = self._surgeon_inputs(job)
        if run.result is None or run.export_variant is None:
            raise PermanentJobError("there is no finished Hook Surgeon result to export from")
        variant = next(
            (v for v in run.result.get("variants", []) if v.get("id") == run.export_variant), None
        )
        if variant is None:
            raise PermanentJobError(f"no variant {run.export_variant!r} in this run")
        edits = [Edit.model_validate(e) for e in variant["edits"]]
        name = f"export-{run.export_variant}.mp4"
        with tempfile.TemporaryDirectory(prefix="hooklab-surgeon-export-") as tmp:
            try:
                with self.storage.local_path(key) as path:
                    out = render(
                        path,
                        edits,
                        timeline,
                        Path(tmp) / name,
                        proxy=False,
                        length_s=None,
                        timeout_s=900.0,
                    )
            except StorageError as exc:
                raise PermanentJobError(f"the stored upload is missing: {exc}") from exc
            stored = surgeon_store.run_key(run.id, name)
            self.storage.put_file(stored, out)
        self.queue.add_event(job.id, "export", "succeeded", name)

        def save(conn: Connection) -> uuid.UUID:
            surgeon_store.save_export(conn, run.id, stored)
            return run.report_id

        return save

    def saver(self, job: ClaimedJob, report: Report) -> Callable[[Connection], uuid.UUID]:
        def save(conn: Connection) -> uuid.UUID:
            return repo.insert_report(
                conn,
                workspace_id=job.workspace_id,
                video_id=job.video_id,
                job_id=job.id,
                report=report,
            )

        return save
