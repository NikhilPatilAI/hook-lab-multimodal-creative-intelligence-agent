"""Installing published weights: checksum first, then a safe extract into data/models."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import tarfile
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def iw() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "install_weights", ROOT / "scripts" / "install_weights.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _archive(
    path: Path, files: dict[str, bytes], extra: list[tarfile.TarInfo] | None = None
) -> str:
    with tarfile.open(path, "w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        for info in extra or []:
            tar.addfile(info)
    return hashlib.sha256(path.read_bytes()).hexdigest()


GOOD = {
    "tier0/LATEST": b"tier0-20261211-94b9b42e",
    "tier0/tier0-20261211-94b9b42e/model.txt": b"trees",
    "tier0/tier0-20261211-94b9b42e/meta.json": b"{}",
    "tier1/LATEST": b"tier1-20261211-dc7407ac",
    "tier1/tier1-20261211-dc7407ac/weights.npz": b"w",
    "MODEL_CARD.md": b"# card",
}


def test_a_verified_archive_installs_and_sets_latest(iw: ModuleType, tmp_path: Path) -> None:
    archive = tmp_path / "w.tar.gz"
    sha = _archive(archive, GOOD)
    dest = tmp_path / "models"
    installed = iw.install(archive, dest, sha)
    assert installed == ["tier0-20261211-94b9b42e", "tier1-20261211-dc7407ac"]
    assert (dest / "tier0" / "LATEST").read_text() == "tier0-20261211-94b9b42e"
    assert (dest / "tier1" / "tier1-20261211-dc7407ac" / "weights.npz").read_bytes() == b"w"
    assert (dest / "MODEL_CARD.md").exists()
    # Installing again replaces the same versions without error.
    assert iw.install(archive, dest, sha) == installed


def test_a_wrong_checksum_writes_nothing(iw: ModuleType, tmp_path: Path) -> None:
    archive = tmp_path / "w.tar.gz"
    _archive(archive, GOOD)
    dest = tmp_path / "models"
    with pytest.raises(iw.WeightsError, match="checksum"):
        iw.install(archive, dest, "0" * 64)
    assert not dest.exists()


@pytest.mark.parametrize(
    "name", ["../evil.txt", "tier0/../../evil.txt", "/etc/evil", "notes/readme.txt"]
)
def test_entries_outside_the_model_folders_are_refused(
    iw: ModuleType, tmp_path: Path, name: str
) -> None:
    archive = tmp_path / "w.tar.gz"
    sha = _archive(archive, {**GOOD, name: b"x"})
    dest = tmp_path / "models"
    with pytest.raises(iw.WeightsError):
        iw.install(archive, dest, sha)
    assert not dest.exists()
    assert not (tmp_path / "evil.txt").exists()


def test_links_are_refused(iw: ModuleType, tmp_path: Path) -> None:
    link = tarfile.TarInfo("tier0/tier0-20261211-94b9b42e/link")
    link.type = tarfile.SYMTYPE
    link.linkname = "/etc/passwd"
    archive = tmp_path / "w.tar.gz"
    sha = _archive(archive, GOOD, extra=[link])
    with pytest.raises(iw.WeightsError, match="link"):
        iw.install(archive, tmp_path / "models", sha)


def test_latest_must_name_a_version_in_the_archive(iw: ModuleType, tmp_path: Path) -> None:
    archive = tmp_path / "w.tar.gz"
    sha = _archive(archive, {**GOOD, "tier1/LATEST": b"tier1-missing"})
    with pytest.raises(iw.WeightsError, match="LATEST"):
        iw.install(archive, tmp_path / "models", sha)


def test_checksum_is_read_from_sha256sums(iw: ModuleType, tmp_path: Path) -> None:
    sums = tmp_path / "SHA256SUMS"
    sums.write_text(f"{'a' * 64}  other.tar.gz\n{'b' * 64}  w.tar.gz\n")
    assert iw.expected_sha256(sums, "w.tar.gz") == "b" * 64
    with pytest.raises(iw.WeightsError, match=r"missing\.tar\.gz"):
        iw.expected_sha256(sums, "missing.tar.gz")
