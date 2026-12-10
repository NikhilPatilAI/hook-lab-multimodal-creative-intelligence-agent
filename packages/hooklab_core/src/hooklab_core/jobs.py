"""One analysis job: stored upload, perception (with the Postgres stage cache), score, report."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass, field

from sqlalchemy import Connection, Engine

from hooklab_core.config import Settings
from hooklab_core.db import repo
from hooklab_core.db.stage_cache import PgStageCache
from hooklab_core.media.validate import UploadRejected
from hooklab_core.perception.pipeline import Engines, PerceptionError, perceive
from hooklab_core.queue import ClaimedJob, Queue
from hooklab_core.report import Report, build_report
from hooklab_core.retrieval.embed import TextEmbedder
from hooklab_core.retrieval.examples import find_examples
from hooklab_core.scoring import Scorer
from hooklab_core.storage import Storage, StorageError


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
            self.embedder(),
            min_percentile=self.settings.library_min_percentile,
        )
        self.queue.add_event(job.id, "examples", examples.status, examples.reason[:200])
        report = report.model_copy(update={"examples": examples})
        return report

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
