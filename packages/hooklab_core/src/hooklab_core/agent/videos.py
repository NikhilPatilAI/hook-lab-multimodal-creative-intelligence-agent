"""Videos for MCP clients: list a workspace's uploads and start or follow their analysis.

An MCP client cannot stream a 200 MB file, so videos are uploaded in the app or with
``POST /v1/videos``; ``analyze_video`` then works from the video id. Starting an analysis goes
through the same quota check as an upload, so a client cannot spend more than the plan allows.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

from sqlalchemy import Engine, select

from hooklab_core.db import repo
from hooklab_core.db.tables import jobs, videos
from hooklab_core.queue import Queue

AnalyzeStatus = Literal["ready", "queued", "running"]


@dataclass(frozen=True, slots=True)
class VideoItem:
    id: uuid.UUID
    filename: str
    duration_s: float
    created_at: datetime
    report_id: uuid.UUID | None


@dataclass(frozen=True, slots=True)
class AnalyzeState:
    status: AnalyzeStatus
    job_id: uuid.UUID
    report_id: uuid.UUID | None
    started_now: bool


class VideoService(Protocol):
    def list_videos(self, workspace_id: uuid.UUID, limit: int) -> list[VideoItem]: ...

    def analyze(self, workspace_id: uuid.UUID, video_id: uuid.UUID) -> AnalyzeState:
        """Raises ``LookupError`` for another workspace's video and ``QuotaExceeded`` when a
        new analysis is needed and the plan has none left."""
        ...


class PgVideoService:
    def __init__(self, engine: Engine, queue: Queue) -> None:
        self.engine = engine
        self.queue = queue

    def list_videos(self, workspace_id: uuid.UUID, limit: int) -> list[VideoItem]:
        done = (
            select(jobs.c.report_id)
            .where(
                jobs.c.video_id == videos.c.id,
                jobs.c.kind == "analyse",
                jobs.c.status == "succeeded",
            )
            .order_by(jobs.c.created_at.desc())
            .limit(1)
            .scalar_subquery()
        )
        with self.engine.connect() as conn:
            rows = conn.execute(
                select(
                    videos.c.id,
                    videos.c.filename,
                    videos.c.duration_s,
                    videos.c.created_at,
                    done,
                )
                .where(videos.c.workspace_id == workspace_id)
                .order_by(videos.c.created_at.desc())
                .limit(limit)
            ).all()
        return [VideoItem(*row) for row in rows]

    def analyze(self, workspace_id: uuid.UUID, video_id: uuid.UUID) -> AnalyzeState:
        if repo.get_video(self.engine, workspace_id, video_id) is None:
            raise LookupError("no such video")
        finished = repo.finished_analysis(self.engine, workspace_id, video_id)
        if finished is not None:
            job = repo.get_job(self.engine, workspace_id, finished)
            if job is None:  # deleted between the two reads
                raise LookupError("no such video")
            return AnalyzeState("ready", job.id, job.report_id, started_now=False)
        with self.engine.connect() as conn:
            active = conn.execute(
                select(jobs.c.id, jobs.c.status)
                .where(
                    jobs.c.workspace_id == workspace_id,
                    jobs.c.video_id == video_id,
                    jobs.c.kind == "analyse",
                    jobs.c.status.in_(("queued", "running")),
                )
                .order_by(jobs.c.created_at.desc())
                .limit(1)
            ).one_or_none()
        if active is not None:
            status: AnalyzeStatus = "running" if active[1] == "running" else "queued"
            return AnalyzeState(status, active[0], None, started_now=False)
        job_id = self.queue.enqueue_analysis(workspace_id, video_id)
        return AnalyzeState("queued", job_id, None, started_now=True)
