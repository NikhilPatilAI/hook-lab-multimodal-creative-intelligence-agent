"""What the integration tests share: rows (a workspace with a video) and fast stub engines."""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from sqlalchemy import Engine, insert

from hooklab_core.db.tables import videos, workspaces
from hooklab_core.perception.schema import Transcript, Word


def make_workspace(engine: Engine, name: str = "test") -> uuid.UUID:
    with engine.begin() as conn:
        return conn.execute(insert(workspaces).values(name=name).returning(workspaces.c.id)).one()[
            0
        ]


def make_video(engine: Engine, workspace_id: uuid.UUID, seed: str = "v") -> uuid.UUID:
    sha = hashlib.sha256(seed.encode()).hexdigest()
    with engine.begin() as conn:
        row = conn.execute(
            insert(videos)
            .values(
                workspace_id=workspace_id,
                sha256=sha,
                filename=f"{seed}.mp4",
                size_bytes=1,
                duration_s=1.0,
                storage_key=f"videos/{sha[:2]}/{sha}.mp4",
            )
            .returning(videos.c.id)
        ).one()
    return row[0]


class StubAsr:
    """Fast stand in for Whisper: fixed words, counts its calls."""

    name = "stub-asr"
    version = "stub-asr-1"

    def __init__(self) -> None:
        self.calls = 0

    def transcribe(self, wav: Path) -> Transcript:
        self.calls += 1
        return Transcript(
            engine=self.name,
            model="stub",
            language="en",
            language_probability=1.0,
            text="hello there",
            romanized=None,
            words=[Word(text="hello", start=3.1, end=3.4), Word(text="there", start=3.5, end=3.9)],
        )


class StubOcr:
    """Fast stand in for RapidOCR: one caption on any bright frame, counts its calls."""

    name = "stub-ocr"
    version = "stub-ocr-1"

    def __init__(self) -> None:
        self.calls = 0

    def read(self, rgb: NDArray[np.uint8]) -> list[tuple[NDArray[np.float32], str, float]]:
        self.calls += 1
        quad = np.array([[100, 500], [600, 500], [600, 600], [100, 600]], dtype=np.float32)
        return [(quad, "Stub caption", 0.99)] if rgb.mean() > 40 else []
