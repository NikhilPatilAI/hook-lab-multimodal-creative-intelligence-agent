"""Stage cache keyed by (video_sha256, stage, version)."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import BaseModel

from hooklab_core.cache import StageCache

SHA = "ab" * 32


class Out(BaseModel):
    value: int
    label: str


class Other(BaseModel):
    something_else: float


def test_miss_then_hit(tmp_path: Path) -> None:
    cache = StageCache(tmp_path)
    assert cache.get(SHA, "asr", "v1", Out) is None
    cache.put(SHA, "asr", "v1", Out(value=1, label="x"))
    assert cache.get(SHA, "asr", "v1", Out) == Out(value=1, label="x")


def test_version_is_part_of_the_key(tmp_path: Path) -> None:
    cache = StageCache(tmp_path)
    cache.put(SHA, "asr", "v1", Out(value=1, label="x"))
    assert cache.get(SHA, "asr", "v2", Out) is None


def test_corrupt_entry_is_a_miss_and_is_removed(tmp_path: Path) -> None:
    cache = StageCache(tmp_path)
    cache.put(SHA, "ocr", "v1", Out(value=1, label="x"))
    path = cache.path(SHA, "ocr", "v1")
    path.write_text("{not json", encoding="utf-8")
    assert cache.get(SHA, "ocr", "v1", Out) is None
    assert not path.exists()


def test_schema_change_is_a_miss(tmp_path: Path) -> None:
    cache = StageCache(tmp_path)
    cache.put(SHA, "ocr", "v1", Out(value=1, label="x"))
    assert cache.get(SHA, "ocr", "v1", Other) is None


@pytest.mark.parametrize(
    ("sha", "stage", "version"),
    [
        ("not-a-sha", "asr", "v1"),
        (SHA.upper(), "asr", "v1"),
        (SHA, "../etc", "v1"),
        (SHA, "asr", "v1/../../x"),
        (SHA, "", "v1"),
    ],
)
def test_rejects_unsafe_keys(tmp_path: Path, sha: str, stage: str, version: str) -> None:
    with pytest.raises(ValueError, match="cache key"):
        StageCache(tmp_path).path(sha, stage, version)
