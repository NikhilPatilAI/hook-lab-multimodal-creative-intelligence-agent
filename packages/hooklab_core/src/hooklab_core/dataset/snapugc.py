"""SnapUGC (Li et al., ECCV 2024; VQualA 2025 release): labels, frozen splits and clip download.

The release is two CSV files on the authors' Google Drive: ``train_data.csv`` (Id, Title,
Description, Download_link, ECR) and ``val_data.csv`` (no ECR). ECR in this release is
rank-normalised to 0..1, so a model trained on it predicts a rank among Spotlight videos, not a
share of viewers (ADR 0010). Videos live on Snapchat's CDN; many links no longer resolve.

Splits are a pure function of the video id (a salted hash), so they are frozen without
depending on which links still work, and the official unlabeled val set is never used.
"""

from __future__ import annotations

import csv
import hashlib
import math
import random
import re
import shutil
import tempfile
import urllib.request
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal
from urllib.parse import urlsplit

from hooklab_core.config import Settings
from hooklab_core.media.ffmpeg import input_args, run_tool
from hooklab_core.media.validate import UploadRejected, sniff_container, validate_upload

Split = Literal["train", "val", "test"]

ALLOWED_HOSTS: Final = frozenset({"cf-st.sc-cdn.net", "bolt-gcdn.sc-cdn.net"})
SPLIT_SALT: Final = "hooklab-snapugc-v1"
CLIP_SECONDS: Final = 10.0
MAX_DOWNLOAD_BYTES: Final = 50 * 1024 * 1024
DOWNLOAD_TIMEOUT_S: Final = 60.0
_ID: Final = re.compile(r"^[0-9a-f]{32}$")
_FIELDS: Final = ("Id", "Title", "Description", "Download_link")


class LabelsError(ValueError):
    """The label file is not what the SnapUGC release looks like."""


class ClipUnavailable(RuntimeError):
    """The link is dead or the file is not a usable video; the reason is in the message."""


@dataclass(frozen=True)
class LabelRow:
    id: str
    title: str
    description: str
    url: str
    ecr: float | None


def allowed_url(url: str) -> bool:
    parts = urlsplit(url)
    return parts.scheme == "https" and parts.hostname in ALLOWED_HOSTS


def read_labels(path: Path) -> list[LabelRow]:
    """Parse a SnapUGC CSV. Errors name the line (the header is line 1)."""
    csv.field_size_limit(10_000_000)
    rows: list[LabelRow] = []
    seen: set[str] = set()
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        header = tuple(reader.fieldnames or ())
        if header[: len(_FIELDS)] != _FIELDS:
            raise LabelsError(f"{path.name}: unexpected columns {header}")
        has_ecr = "ECR" in header
        for line, raw in enumerate(reader, start=2):
            video_id = (raw.get("Id") or "").strip()
            if not _ID.match(video_id):
                raise LabelsError(f"{path.name} line {line}: bad id {video_id[:40]!r}")
            if video_id in seen:
                raise LabelsError(f"{path.name} line {line}: duplicate id {video_id}")
            url = (raw.get("Download_link") or "").strip()
            if not allowed_url(url):
                raise LabelsError(f"{path.name} line {line}: link is not an https Snap CDN URL")
            ecr: float | None = None
            if has_ecr:
                try:
                    ecr = float(raw.get("ECR") or "")
                except ValueError as exc:
                    raise LabelsError(f"{path.name} line {line}: ECR is not a number") from exc
                if not math.isfinite(ecr) or not 0.0 <= ecr <= 1.0:
                    raise LabelsError(f"{path.name} line {line}: ECR {ecr} is outside 0..1")
            seen.add(video_id)
            rows.append(
                LabelRow(
                    id=video_id,
                    title=(raw.get("Title") or "").strip(),
                    description=(raw.get("Description") or "").strip(),
                    url=url,
                    ecr=ecr,
                )
            )
    return rows


def split_of(video_id: str) -> Split:
    """70% train, 15% val, 15% test, from a salted SHA-256 of the id."""
    digest = hashlib.sha256(f"{SPLIT_SALT}:{video_id}".encode()).digest()
    bucket = int.from_bytes(digest[:8], "big") % 100
    if bucket < 70:
        return "train"
    return "val" if bucket < 85 else "test"


def sample_order(ids: Sequence[str], *, seed: int) -> list[str]:
    """The order in which ids are tried: a seeded shuffle, so ``N`` alive clips are always the
    first alive ones of the same permutation."""
    order = sorted(ids)
    random.Random(seed).shuffle(order)  # noqa: S311 (sampling, not security)
    return order


def fetch_clip(row: LabelRow, dest: Path, settings: Settings) -> float:
    """Download one video (size capped), keep only its first 10 s, validate it as an upload.
    Returns the clip duration in seconds. Raises :class:`ClipUnavailable`."""
    if not allowed_url(row.url):
        raise ClipUnavailable("link is not an https Snap CDN URL")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="snapugc-") as tmp:
        original = Path(tmp) / "original.mp4"
        _download(row.url, original)
        with original.open("rb") as handle:
            family = sniff_container(handle.read(64))
        if family is None:
            raise ClipUnavailable("not a video container")
        cut = Path(tmp) / "clip.mp4"
        try:
            run_tool(
                "ffmpeg",
                [
                    "-nostdin",
                    "-loglevel",
                    "error",
                    *input_args(original, family=family),
                    "-t",
                    f"{CLIP_SECONDS:g}",
                    "-map",
                    "0:v:0",
                    "-map",
                    "0:a:0?",
                    "-c",
                    "copy",
                    "-movflags",
                    "+faststart",
                    "-y",
                    str(cut),
                ],
                timeout_s=min(120.0, settings.ffmpeg_timeout_s),
            )
            _family, info = validate_upload(cut, settings.media_limits(), timeout_s=60.0)
        except (UploadRejected, RuntimeError) as exc:
            raise ClipUnavailable(f"{type(exc).__name__}: {str(exc)[:200]}") from exc
        shutil.move(str(cut), dest)
    return float(info.duration_s or 0.0)


def _download(url: str, dest: Path) -> None:
    # The caller checked allowed_url: https on the two Snap CDN hosts only.
    request = urllib.request.Request(url, headers={"User-Agent": "hooklab-dataset/1"})  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=DOWNLOAD_TIMEOUT_S) as response:  # noqa: S310
            if not allowed_url(response.geturl()):
                raise ClipUnavailable("redirected off the Snap CDN")
            total = 0
            with dest.open("wb") as out:
                while chunk := response.read(1 << 16):
                    total += len(chunk)
                    if total > MAX_DOWNLOAD_BYTES:
                        raise ClipUnavailable("larger than the 50 MB download cap")
                    out.write(chunk)
    except ClipUnavailable:
        raise
    except Exception as exc:  # dead links (404), timeouts, resets
        raise ClipUnavailable(f"{type(exc).__name__}: {str(exc)[:120]}") from exc
