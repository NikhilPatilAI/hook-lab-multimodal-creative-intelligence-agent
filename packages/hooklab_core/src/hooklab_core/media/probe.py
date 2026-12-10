"""ffprobe, parsed into a typed :class:`ProbeInfo`."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from hooklab_core.media.ffmpeg import MediaToolError, input_args, run_tool

Orientation = Literal["portrait", "landscape", "square"]


class ProbeInfo(BaseModel):
    """What ffprobe says about a file. ``width`` and ``height`` are display sizes (rotated)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    duration_s: float = Field(ge=0.0)
    width: int = Field(ge=0)
    height: int = Field(ge=0)
    fps: float | None = None
    has_video: bool
    has_audio: bool
    video_codec: str | None = None
    audio_codec: str | None = None
    rotation: int = 0
    format_name: str = ""
    size_bytes: int | None = None

    @property
    def orientation(self) -> Orientation:
        if self.width == 0 or self.height == 0 or abs(self.height / self.width - 1.0) < 0.05:
            return "square"
        return "portrait" if self.height > self.width else "landscape"


def parse_rate(text: str | None) -> float | None:
    """Parse an ffprobe rate such as ``30000/1001``; zero or junk gives None."""
    if not text:
        return None
    try:
        if "/" in text:
            num, den = (float(x) for x in text.split("/", 1))
            value = num / den if den else 0.0
        else:
            value = float(text)
    except ValueError:
        return None
    return value if value > 0 else None


def _float(value: Any) -> float | None:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if f >= 0 else None


def _rotation(stream: Mapping[str, Any]) -> int:
    raw: Any = None
    for side in stream.get("side_data_list") or []:
        if isinstance(side, Mapping) and "rotation" in side:
            raw = side["rotation"]
            break
    if raw is None:
        raw = (stream.get("tags") or {}).get("rotate")
    try:
        angle = float(raw)
    except (TypeError, ValueError):
        return 0
    return int(round(angle / 90.0) * 90 % 360)


def parse_ffprobe(data: Mapping[str, Any]) -> ProbeInfo:
    """Turn ``ffprobe -show_format -show_streams -of json`` output into :class:`ProbeInfo`."""
    streams = [s for s in data.get("streams") or [] if isinstance(s, Mapping)]
    fmt = data.get("format") or {}
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    width = height = 0
    rotation = 0
    fps: float | None = None
    if video is not None:
        width, height = int(video.get("width") or 0), int(video.get("height") or 0)
        rotation = _rotation(video)
        if rotation in (90, 270):
            width, height = height, width
        fps = parse_rate(video.get("avg_frame_rate")) or parse_rate(video.get("r_frame_rate"))
    duration = _float(fmt.get("duration"))
    for stream in (video, audio):
        if duration is None and stream is not None:
            duration = _float(stream.get("duration"))
    size = fmt.get("size")
    return ProbeInfo(
        duration_s=duration or 0.0,
        width=width,
        height=height,
        fps=fps,
        has_video=video is not None,
        has_audio=audio is not None,
        video_codec=video.get("codec_name") if video is not None else None,
        audio_codec=audio.get("codec_name") if audio is not None else None,
        rotation=rotation,
        format_name=str(fmt.get("format_name") or ""),
        size_bytes=int(size) if isinstance(size, str | int) and str(size).isdigit() else None,
    )


def probe(path: Path, *, family: str | None = None, timeout_s: float = 30.0) -> ProbeInfo:
    """Run ffprobe on ``path``; pass the sniffed container ``family`` for an upload."""
    out = run_tool(
        "ffprobe",
        [
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            *input_args(path, family=family),
        ],
        timeout_s=timeout_s,
    )
    try:
        data = json.loads(out)
    except json.JSONDecodeError as exc:
        raise MediaToolError("ffprobe returned invalid JSON") from exc
    return parse_ffprobe(data)
