"""Stage cache: one JSON file per (video_sha256, stage, version).

Re-uploading the same file reuses every stage whose engine version is unchanged (spec, job
pipeline). The API and workers use the Postgres store with the same key and contract
(``hooklab_core.db.stage_cache.PgStageCache``); the CLI keeps this file cache.
"""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path
from typing import Final, Protocol, TypeVar, runtime_checkable

from pydantic import BaseModel, ValidationError

M = TypeVar("M", bound=BaseModel)
_SHA: Final = re.compile(r"^[0-9a-f]{64}$")
_PART: Final = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")


def check_stage_key(sha256: str, stage: str, version: str) -> None:
    """Raise ``ValueError`` unless every key part is safe to use in a path or a query."""
    if (
        not (_SHA.match(sha256) and _PART.match(stage) and _PART.match(version))
        or ".." in stage + version
    ):
        raise ValueError(f"unsafe cache key: {sha256!r}, {stage!r}, {version!r}")


@runtime_checkable
class StageStore(Protocol):
    """Where stage results live, keyed by (video_sha256, stage, version)."""

    def get(self, sha256: str, stage: str, version: str, model: type[M]) -> M | None: ...

    def put(self, sha256: str, stage: str, version: str, value: BaseModel) -> object: ...


class StageCache:
    """Filesystem cache; writes are atomic so a crash never leaves a half written entry."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def path(self, sha256: str, stage: str, version: str) -> Path:
        check_stage_key(sha256, stage, version)
        return self.root / sha256[:2] / sha256 / f"{stage}@{version}.json"

    def get(self, sha256: str, stage: str, version: str, model: type[M]) -> M | None:
        path = self.path(sha256, stage, version)
        try:
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None
        try:
            return model.model_validate_json(text)
        except ValidationError:
            path.unlink(missing_ok=True)
            return None

    def put(self, sha256: str, stage: str, version: str, value: BaseModel) -> Path:
        path = self.path(sha256, stage, version)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(value.model_dump_json())
            Path(tmp).replace(path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
        return path
