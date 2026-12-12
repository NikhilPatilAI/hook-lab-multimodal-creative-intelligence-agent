"""Rendering edits for real with FFmpeg on a synthetic clip: lengths come out as the time map says,
a silent video renders without an audio chain, and Devanagari text renders."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from tests.core.server.timeline_factory import make_timeline

from hooklab_core.media.ffmpeg import run_tool, tool_path
from hooklab_core.perception.schema import Transcript, Word
from hooklab_core.surgeon.edits import Edit
from hooklab_core.surgeon.render import render

pytestmark = [pytest.mark.media]


def _clip(path: Path, *, seconds: float = 10.0, audio: bool = True) -> Path:
    args = [
        "-hide_banner",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"testsrc2=size=360x640:rate=30:duration={seconds}",
    ]
    if audio:
        args += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-c:a", "aac"]
    args += ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(path)]
    run_tool("ffmpeg", args, timeout_s=60)
    return path


def _duration(path: Path) -> float:
    out = subprocess.run(
        [
            tool_path("ffprobe"),
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        check=True,
        timeout=30,
    ).stdout
    return float(json.loads(out)["format"]["duration"])


def _timeline(*, audio: bool = True, seconds: float = 10.0):  # type: ignore[no-untyped-def]
    base = make_timeline()
    words = [
        Word(text=t, start=2.2 + 0.4 * i, end=2.5 + 0.4 * i)
        for i, t in enumerate(["यह", "देखो", "fix", "your", "hook"])
    ]
    return base.model_copy(
        update={
            "video": base.video.model_copy(
                update={"duration_s": seconds, "width": 360, "height": 640, "has_audio": audio}
            ),
            "transcript": Transcript(
                engine="x",
                model="x",
                language="hi",
                language_probability=None,
                text="",
                romanized=None,
                words=words,
            ),
        }
    )


def test_every_edit_together_renders_and_the_length_follows_the_time_map(tmp_path: Path) -> None:
    src = _clip(tmp_path / "src.mp4")
    edits = [
        Edit(kind="trim_dead_start", length_s=2.0),
        Edit(kind="cold_open", start_s=6.0, length_s=2.0),
        Edit(kind="punch_in"),
        Edit(kind="word_captions"),
        Edit(kind="text_hook_overlay", text="यह देखो: fix your hook {\\b1}"),
    ]
    out = render(src, edits, _timeline(), tmp_path / "v.mp4", proxy=True, length_s=None)
    assert _duration(out) == pytest.approx(10.0 - 2.0 + 2.0, abs=0.15)


def test_speed_intro_shortens_the_intro_and_length_cuts_the_result(tmp_path: Path) -> None:
    src = _clip(tmp_path / "src.mp4")
    sped = render(
        src,
        [Edit(kind="speed_intro", factor=1.2)],
        _timeline(),
        tmp_path / "s.mp4",
        proxy=True,
        length_s=None,
    )
    assert _duration(sped) == pytest.approx(10.0 - 3.0 + 3.0 / 1.2, abs=0.15)
    cut = render(src, [], _timeline(), tmp_path / "c.mp4", proxy=True, length_s=6.4)
    assert _duration(cut) == pytest.approx(6.4, abs=0.1)


def test_a_silent_video_renders_without_audio(tmp_path: Path) -> None:
    src = _clip(tmp_path / "src.mp4", audio=False)
    out = render(
        src,
        [Edit(kind="trim_dead_start", length_s=1.0), Edit(kind="punch_in")],
        _timeline(audio=False),
        tmp_path / "v.mp4",
        proxy=True,
        length_s=None,
    )
    assert _duration(out) == pytest.approx(9.0, abs=0.15)
