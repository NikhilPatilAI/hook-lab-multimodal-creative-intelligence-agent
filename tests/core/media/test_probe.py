"""Parsing ffprobe JSON into a typed ProbeInfo."""

from __future__ import annotations

from typing import Any

import pytest

from hooklab_core.media.probe import parse_ffprobe, parse_rate


def _ffprobe(
    video: dict[str, Any] | None = None, audio: bool = True, fmt: dict[str, Any] | None = None
) -> dict[str, Any]:
    streams: list[dict[str, Any]] = []
    if video is not None:
        streams.append({"index": 0, "codec_type": "video", **video})
    if audio:
        streams.append(
            {"index": 1, "codec_type": "audio", "codec_name": "aac", "sample_rate": "48000"}
        )
    return {
        "streams": streams,
        "format": fmt
        if fmt is not None
        else {"format_name": "mov,mp4,m4a,3gp,3g2,mj2", "duration": "9.010000", "size": "123456"},
    }


VERTICAL = {
    "codec_name": "h264",
    "width": 1080,
    "height": 1920,
    "avg_frame_rate": "30/1",
    "r_frame_rate": "30/1",
    "duration": "9.000000",
}


@pytest.mark.parametrize(
    ("text", "value"),
    [("30000/1001", 29.97003), ("30/1", 30.0), ("25", 25.0), ("0/0", None), ("", None)],
)
def test_parse_rate(text: str, value: float | None) -> None:
    assert parse_rate(text) == (pytest.approx(value) if value is not None else None)


def test_vertical_video_with_audio() -> None:
    info = parse_ffprobe(_ffprobe(VERTICAL))
    assert info.duration_s == pytest.approx(9.01)
    assert (info.width, info.height, info.fps) == (1080, 1920, 30.0)
    assert info.has_video
    assert info.has_audio
    assert (info.video_codec, info.audio_codec) == ("h264", "aac")
    assert info.rotation == 0
    assert info.orientation == "portrait"
    assert info.size_bytes == 123456


def test_rotation_metadata_swaps_the_display_size() -> None:
    rotated = {
        **VERTICAL,
        "width": 1920,
        "height": 1080,
        "side_data_list": [{"side_data_type": "Display Matrix", "rotation": -90}],
    }
    info = parse_ffprobe(_ffprobe(rotated))
    assert info.rotation == 270
    assert (info.width, info.height) == (1080, 1920)


def test_legacy_rotate_tag() -> None:
    rotated = {**VERTICAL, "width": 1920, "height": 1080, "tags": {"rotate": "90"}}
    info = parse_ffprobe(_ffprobe(rotated))
    assert (info.rotation, info.width, info.height) == (90, 1080, 1920)


def test_video_without_audio() -> None:
    info = parse_ffprobe(_ffprobe(VERTICAL, audio=False))
    assert not info.has_audio
    assert info.audio_codec is None


def test_audio_only_file_has_no_video() -> None:
    info = parse_ffprobe(_ffprobe(None))
    assert not info.has_video
    assert (info.width, info.height) == (0, 0)


def test_falls_back_to_the_stream_duration() -> None:
    info = parse_ffprobe(_ffprobe(VERTICAL, fmt={"format_name": "matroska,webm"}))
    assert info.duration_s == pytest.approx(9.0)
    assert info.size_bytes is None


def test_garbage_gives_an_empty_probe() -> None:
    info = parse_ffprobe({})
    assert not info.has_video
    assert info.duration_s == 0.0


@pytest.mark.parametrize(
    ("w", "h", "orientation"), [(1280, 720, "landscape"), (1080, 1080, "square")]
)
def test_orientation(w: int, h: int, orientation: str) -> None:
    info = parse_ffprobe(_ffprobe({**VERTICAL, "width": w, "height": h}))
    assert info.orientation == orientation
