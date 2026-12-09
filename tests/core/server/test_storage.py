"""Local object storage: atomic writes and keys that cannot escape the root."""

from __future__ import annotations

from pathlib import Path

import pytest

from hooklab_core.storage import LocalStorage, StorageError, video_key

SHA = "ab" + "c" * 62


def test_put_then_read_back(tmp_path: Path) -> None:
    src = tmp_path / "in.mp4"
    src.write_bytes(b"video bytes")
    store = LocalStorage(tmp_path / "store")
    key = video_key(SHA, ".mp4")
    store.put_file(key, src)
    assert store.exists(key)
    with store.local_path(key) as path:
        assert path.read_bytes() == b"video bytes"
    assert src.exists(), "the source is copied, not moved"


def test_video_key_is_sharded_by_hash() -> None:
    assert video_key(SHA, ".MP4") == f"videos/ab/{SHA}.mp4"


def test_video_key_rejects_bad_input() -> None:
    with pytest.raises(ValueError):
        video_key("not-a-sha", ".mp4")
    with pytest.raises(ValueError):
        video_key(SHA, ".exe/../x")


@pytest.mark.parametrize(
    "key",
    [
        "../escape",
        "videos/../../x",
        "/abs/path",
        "C:/x",
        "videos" + chr(92) + "x",
        "",
        "a//b",
        "Upper/x",
        "a/",
    ],
)
def test_unsafe_keys_are_refused(tmp_path: Path, key: str) -> None:
    store = LocalStorage(tmp_path)
    with pytest.raises(StorageError):
        store.exists(key)


def test_missing_key_raises_on_read(tmp_path: Path) -> None:
    store = LocalStorage(tmp_path)
    with pytest.raises(StorageError), store.local_path("videos/ab/missing.mp4"):
        pass


def test_delete_is_idempotent(tmp_path: Path) -> None:
    src = tmp_path / "in.bin"
    src.write_bytes(b"x")
    store = LocalStorage(tmp_path / "s")
    store.put_file("a/b.bin", src)
    store.delete("a/b.bin")
    store.delete("a/b.bin")
    assert not store.exists("a/b.bin")


def test_ping_creates_and_checks_the_root(tmp_path: Path) -> None:
    store = LocalStorage(tmp_path / "new-root")
    store.ping()
    assert (tmp_path / "new-root").is_dir()
