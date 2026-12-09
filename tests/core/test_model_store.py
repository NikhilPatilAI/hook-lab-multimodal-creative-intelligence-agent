"""Pinned model files: checksums, plain local folders, no network when the file is there."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from hooklab_core import model_store
from hooklab_core.model_store import (
    HfFile,
    ModelIntegrityError,
    ModelUnavailable,
    fetch_hf_file,
    model_dir,
    verify,
)

DATA = b"hook lab test weights\n"
SHA256 = hashlib.sha256(DATA).hexdigest()
GIT_SHA1 = hashlib.sha1(b"blob %d\0" % len(DATA) + DATA, usedforsecurity=False).hexdigest()
REV = "0123456789abcdef0123456789abcdef01234567"


def _spec(**kw: str) -> HfFile:
    return HfFile(repo="org/repo", revision=REV, filename="sub/w.bin", **kw)


def test_model_dir_is_per_repo_and_revision(tmp_path: Path) -> None:
    path = model_dir(tmp_path, "org/repo", REV)
    assert path == tmp_path / "models" / "org--repo" / REV


@pytest.mark.parametrize(
    ("repo", "rev"), [("../x", REV), ("org/repo", "../../etc"), ("org/repo", "main")]
)
def test_model_dir_rejects_unsafe_or_unpinned_names(tmp_path: Path, repo: str, rev: str) -> None:
    with pytest.raises(ValueError, match="model"):
        model_dir(tmp_path, repo, rev)


def test_verify_accepts_matching_hashes(tmp_path: Path) -> None:
    f = tmp_path / "w.bin"
    f.write_bytes(DATA)
    verify(f, _spec(sha256=SHA256))
    verify(f, _spec(git_sha1=GIT_SHA1))


def test_verify_rejects_a_tampered_file(tmp_path: Path) -> None:
    f = tmp_path / "w.bin"
    f.write_bytes(DATA + b"x")
    with pytest.raises(ModelIntegrityError, match="SHA-256"):
        verify(f, _spec(sha256=SHA256))
    with pytest.raises(ModelIntegrityError, match="git blob"):
        verify(f, _spec(git_sha1=GIT_SHA1))


def test_cached_file_is_used_without_network(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = model_dir(tmp_path, "org/repo", REV) / "sub" / "w.bin"
    target.parent.mkdir(parents=True)
    target.write_bytes(DATA)

    def _no_network(*_: object, **__: object) -> str:
        raise AssertionError("network used")

    monkeypatch.setattr(model_store, "_hf_hub_download", _no_network)
    assert fetch_hf_file(_spec(sha256=SHA256), tmp_path, allow_download=False) == target


def test_missing_file_without_downloads_is_unavailable(tmp_path: Path) -> None:
    with pytest.raises(ModelUnavailable, match="downloads are off"):
        fetch_hf_file(_spec(sha256=SHA256), tmp_path, allow_download=False)


def test_download_lands_in_a_plain_folder_and_is_verified(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict[str, object]] = []

    def _fake(repo_id: str, filename: str, *, revision: str, local_dir: Path) -> str:
        calls.append({"repo": repo_id, "filename": filename, "revision": revision})
        out = Path(local_dir) / filename
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(DATA)
        return str(out)

    monkeypatch.setattr(model_store, "_hf_hub_download", _fake)
    path = fetch_hf_file(_spec(sha256=SHA256), tmp_path)
    assert path.read_bytes() == DATA
    assert not path.is_symlink()
    assert calls == [{"repo": "org/repo", "filename": "sub/w.bin", "revision": REV}]


def test_corrupt_download_is_removed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def _fake(repo_id: str, filename: str, *, revision: str, local_dir: Path) -> str:
        out = Path(local_dir) / filename
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"evil")
        return str(out)

    monkeypatch.setattr(model_store, "_hf_hub_download", _fake)
    with pytest.raises(ModelIntegrityError):
        fetch_hf_file(_spec(sha256=SHA256), tmp_path)
    assert not (model_dir(tmp_path, "org/repo", REV) / "sub" / "w.bin").exists()


def test_snapshot_is_reused_once_complete(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    def _fake(repo_id: str, *, revision: str, local_dir: Path) -> str:
        calls.append(repo_id)
        (Path(local_dir) / "model.bin").write_bytes(DATA)
        return str(local_dir)

    monkeypatch.setattr(model_store, "_snapshot_download", _fake)
    first = model_store.fetch_hf_snapshot("org/repo", REV, tmp_path)
    second = model_store.fetch_hf_snapshot("org/repo", REV, tmp_path, allow_download=False)
    assert first == second
    assert (first / "model.bin").is_file()
    assert calls == ["org/repo"]
