"""Upload hardening: allowed extension, magic bytes, size, then ffprobe caps.

Every rejection carries a stable ``code`` that the API maps to a 4xx response and the UI explains.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Final

from hooklab_core.media.ffmpeg import MediaToolError
from hooklab_core.media.probe import ProbeInfo, probe

ALLOWED_EXTENSIONS: Final = frozenset({".mp4", ".mov", ".m4v", ".webm", ".mkv"})
_FAMILY: Final = {
    ".mp4": "isobmff",
    ".mov": "isobmff",
    ".m4v": "isobmff",
    ".webm": "matroska",
    ".mkv": "matroska",
}
_BMFF_BOXES: Final = frozenset({b"ftyp", b"moov", b"mdat", b"wide", b"free", b"skip", b"pnot"})
_EBML: Final = b"\x1a\x45\xdf\xa3"


class UploadRejected(ValueError):
    """The file is not a video we accept. ``code`` is stable; the message is for people."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class MediaLimits:
    """Caps from the spec: 3 minutes, 200 MB, and at most 4K."""

    max_bytes: int = 200 * 1024 * 1024
    max_duration_s: float = 180.0
    min_duration_s: float = 0.5
    max_long_side_px: int = 4096
    max_pixels: int = 3840 * 2160


def sniff_container(head: bytes) -> str | None:
    """Container family from the first bytes: ``isobmff`` (MP4, MOV) or ``matroska`` (MKV, WebM)."""
    if head[:4] == _EBML:
        return "matroska"
    if len(head) >= 8 and head[4:8] in _BMFF_BOXES:
        return "isobmff"
    return None


def check_upload_file(path: Path, limits: MediaLimits = MediaLimits()) -> str:
    """Cheap checks before any decoder sees the file. Returns the container family."""
    ext = path.suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise UploadRejected(
            "bad_extension", f"Only {', '.join(sorted(ALLOWED_EXTENSIONS))} files are accepted."
        )
    if not path.is_file():
        raise UploadRejected("not_found", "The uploaded file could not be found.")
    size = path.stat().st_size
    if size == 0:
        raise UploadRejected("empty", "The file is empty.")
    if size > limits.max_bytes:
        raise UploadRejected(
            "too_large", f"The file is larger than {limits.max_bytes // (1024 * 1024)} MB."
        )
    with path.open("rb") as fh:
        head = fh.read(16)
    family = sniff_container(head)
    if family is None:
        raise UploadRejected("bad_magic", "The file content is not an MP4, MOV, MKV or WebM video.")
    if family != _FAMILY[ext]:
        raise UploadRejected(
            "container_mismatch", f"The file content does not match its {ext} extension."
        )
    return family


def check_probe(info: ProbeInfo, limits: MediaLimits = MediaLimits()) -> None:
    """Caps that need ffprobe: a video stream, duration and resolution."""
    if not info.has_video or info.width == 0 or info.height == 0:
        raise UploadRejected("no_video_stream", "The file has no video stream.")
    if info.duration_s < limits.min_duration_s:
        raise UploadRejected(
            "too_short", f"The video is shorter than {limits.min_duration_s:g} seconds."
        )
    if info.duration_s > limits.max_duration_s:
        raise UploadRejected(
            "too_long", f"The video is longer than {limits.max_duration_s / 60:g} minutes."
        )
    if (
        max(info.width, info.height) > limits.max_long_side_px
        or info.width * info.height > limits.max_pixels
    ):
        raise UploadRejected("resolution_too_high", "The video resolution is above 4K.")


def validate_upload(
    path: Path, limits: MediaLimits = MediaLimits(), *, timeout_s: float = 30.0
) -> tuple[str, ProbeInfo]:
    """All upload checks; returns the container family and the probe."""
    family = check_upload_file(path, limits)
    try:
        info = probe(path, family=family, timeout_s=timeout_s)
    except MediaToolError as exc:
        raise UploadRejected("probe_failed", "The video could not be read.") from exc
    check_probe(info, limits)
    return family, info
