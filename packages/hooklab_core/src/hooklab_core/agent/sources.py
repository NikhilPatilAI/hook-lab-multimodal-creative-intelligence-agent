"""Where tools read reports and videos from, always scoped to one workspace."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from sqlalchemy import Engine

from hooklab_core.db import repo
from hooklab_core.report import Report
from hooklab_core.storage import Storage


@dataclass(frozen=True)
class StoredReport:
    report_id: uuid.UUID
    video_id: uuid.UUID
    report: Report


class ReportSource(Protocol):
    def get(self, workspace_id: uuid.UUID, report_id: uuid.UUID) -> StoredReport | None: ...

    def video_path(
        self, workspace_id: uuid.UUID, video_id: uuid.UUID
    ) -> AbstractContextManager[Path | None]: ...


class PgReportSource:
    """Reports and videos from Postgres and object storage. Another workspace's id is None."""

    def __init__(self, engine: Engine, storage: Storage) -> None:
        self._engine = engine
        self._storage = storage

    def get(self, workspace_id: uuid.UUID, report_id: uuid.UUID) -> StoredReport | None:
        row = repo.get_report(self._engine, workspace_id, report_id)
        if row is None:
            return None
        return StoredReport(row.id, row.video_id, Report.model_validate(row.payload))

    @contextmanager
    def video_path(self, workspace_id: uuid.UUID, video_id: uuid.UUID) -> Iterator[Path | None]:
        video = repo.get_video(self._engine, workspace_id, video_id)
        if video is None:
            yield None
            return
        with self._storage.local_path(video.storage_key) as path:
            yield path


@dataclass
class MemoryReportSource:
    """In memory reports for tests and the recorded scenarios."""

    reports: dict[tuple[uuid.UUID, uuid.UUID], StoredReport] = field(default_factory=dict)
    videos: dict[tuple[uuid.UUID, uuid.UUID], Path] = field(default_factory=dict)

    def add(self, workspace_id: uuid.UUID, stored: StoredReport) -> None:
        self.reports[(workspace_id, stored.report_id)] = stored

    def get(self, workspace_id: uuid.UUID, report_id: uuid.UUID) -> StoredReport | None:
        return self.reports.get((workspace_id, report_id))

    @contextmanager
    def video_path(self, workspace_id: uuid.UUID, video_id: uuid.UUID) -> Iterator[Path | None]:
        yield self.videos.get((workspace_id, video_id))
