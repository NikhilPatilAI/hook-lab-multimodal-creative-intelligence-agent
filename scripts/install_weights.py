"""Install published Hook Lab weights into data/models: verify the checksum, then extract safely.

    gh release download weights-v1 --repo NikhilPatilAI/hook-lab-multimodal-creative-intelligence-agent -D data/weights
    python scripts/install_weights.py data/weights/hooklab-weights-v1.tar.gz \
        --sums data/weights/SHA256SUMS

(`make weights` runs both.) Standard library only, so it runs wherever Python 3.12+ does.

The archive must hold only tier0/ and tier1/ model folders, their LATEST pointers and
MODEL_CARD.md: regular files with plain relative names. Anything else (links, absolute paths,
"..", other folders) stops the install before a single file is written.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

TIERS = ("tier0", "tier1")
VERSION = re.compile(r"^tier[01]-\d{8}-[0-9a-f]{8}$")
FILE = re.compile(r"^[A-Za-z0-9_.-]+$")
ROOT = Path(__file__).resolve().parents[1]


class WeightsError(RuntimeError):
    """The archive is not a valid Hook Lab weights release."""


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def expected_sha256(sums: Path, name: str) -> str:
    for line in sums.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].lstrip("*") == name:
            return parts[0].lower()
    raise WeightsError(f"{sums.name} has no line for {name}")


def _check_member(member: tarfile.TarInfo) -> None:
    path = PurePosixPath(member.name)
    if member.issym() or member.islnk():
        raise WeightsError(f"link in archive: {member.name}")
    if not (member.isfile() or member.isdir()):
        raise WeightsError(f"not a file or folder: {member.name}")
    parts = path.parts
    if path.is_absolute() or ".." in parts or not parts:
        raise WeightsError(f"unsafe path: {member.name}")
    if parts == ("MODEL_CARD.md",) and member.isfile():
        return
    if parts[0] not in TIERS:
        raise WeightsError(f"unexpected entry: {member.name}")
    if len(parts) == 1 and member.isdir():
        return
    if len(parts) == 2 and parts[1] == "LATEST" and member.isfile():
        return
    if len(parts) >= 2 and VERSION.match(parts[1]) and parts[1].startswith(parts[0]):
        if len(parts) == 2 and member.isdir():
            return
        if len(parts) == 3 and member.isfile() and FILE.match(parts[2]):
            return
    raise WeightsError(f"unexpected entry: {member.name}")


def install(archive: Path, dest: Path, sha256: str) -> list[str]:
    """Verify, validate every entry, then install; returns the versions LATEST now names."""
    if sha256_of(archive) != sha256.lower():
        raise WeightsError(f"checksum mismatch for {archive.name}: refusing to install")
    with tarfile.open(archive, "r:gz") as tar:
        members = tar.getmembers()
        for member in members:
            _check_member(member)
        latest: dict[str, str] = {}
        for tier in TIERS:
            pointer = next((m for m in members if m.name == f"{tier}/LATEST"), None)
            if pointer is None:
                raise WeightsError(f"{tier}/LATEST is missing")
            handle = tar.extractfile(pointer)
            if handle is None:
                raise WeightsError(f"{tier}/LATEST is not readable")
            version = handle.read().decode("utf-8").strip()
            if not VERSION.match(version) or not any(
                PurePosixPath(m.name).parts[:2] == (tier, version) and m.isfile() for m in members
            ):
                raise WeightsError(f"{tier}/LATEST names {version!r}, which is not in the archive")
            latest[tier] = version
        with tempfile.TemporaryDirectory() as tmp:
            staging = Path(tmp)
            for member in members:
                if not member.isfile():
                    continue
                target = staging.joinpath(*PurePosixPath(member.name).parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                source = tar.extractfile(member)
                if source is None:
                    raise WeightsError(f"{member.name} is not readable")
                with target.open("wb") as out:
                    shutil.copyfileobj(source, out)
            for tier, version in latest.items():
                (dest / tier).mkdir(parents=True, exist_ok=True)
                final = dest / tier / version
                if final.exists():
                    shutil.rmtree(final)
                shutil.copytree(staging / tier / version, final)
                (dest / tier / "LATEST").write_text(version, encoding="utf-8")
            card = staging / "MODEL_CARD.md"
            if card.exists():
                shutil.copyfile(card, dest / "MODEL_CARD.md")
    return [latest[t] for t in TIERS]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("archive", type=Path)
    parser.add_argument("--sums", type=Path, required=True, help="the release's SHA256SUMS")
    parser.add_argument("--dest", type=Path, default=ROOT / "data" / "models")
    args = parser.parse_args(argv)
    try:
        versions = install(args.archive, args.dest, expected_sha256(args.sums, args.archive.name))
    except WeightsError as exc:
        print(f"not installed: {exc}", file=sys.stderr)
        return 1
    print(f"installed {', '.join(versions)} into {args.dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
