"""Render a set of edits with FFmpeg: argument lists only, a timeout, temp files cleaned up.

Proxies (360p short side, fast encode) are what variants are scored on; the export renders the
chosen edits again from the original at full resolution.
"""

from __future__ import annotations

import shutil
import tempfile
from collections.abc import Sequence
from importlib import resources
from pathlib import Path
from typing import Final

from hooklab_core.media.ffmpeg import input_args, run_tool
from hooklab_core.media.normalize import proxy_size
from hooklab_core.perception.schema import Timeline
from hooklab_core.surgeon.edits import Edit, ass_document, canonical, filtergraph

PROXY_SHORT_SIDE: Final = 360
MAX_FPS: Final = 30.0
FONTS: Final = ("NotoSans-Bold.ttf", "NotoSansDevanagari-Bold.ttf")
TEXT_EDITS: Final = frozenset({"word_captions", "text_hook_overlay"})


def _even(n: int) -> int:
    return max(2, n // 2 * 2)


def output_size(timeline: Timeline, *, proxy: bool) -> tuple[int, int]:
    w, h = timeline.video.width, timeline.video.height
    if proxy:
        return proxy_size(w, h, PROXY_SHORT_SIDE)
    return _even(w), _even(h)


def render(
    src: Path,
    edits: Sequence[Edit],
    timeline: Timeline,
    out: Path,
    *,
    proxy: bool,
    length_s: float | None,
    timeout_s: float = 300.0,
) -> Path:
    """Write ``out`` (MP4, H.264 and AAC) with ``edits`` applied to ``src``; ``length_s`` cuts
    the result to a fixed length (variants are scored at one length)."""
    ordered = canonical(edits)
    size = output_size(timeline, proxy=proxy)
    fps = min(timeline.video.fps or MAX_FPS, MAX_FPS)
    has_audio = timeline.video.has_audio
    with tempfile.TemporaryDirectory(prefix="hooklab-surgeon-") as tmp:
        work = Path(tmp)
        ass_file: str | None = None
        if any(e.kind in TEXT_EDITS for e in ordered):
            fonts = work / "fonts"
            fonts.mkdir()
            base = resources.files("hooklab_core") / "assets" / "fonts"
            for name in FONTS:
                (fonts / name).write_bytes((base / name).read_bytes())
            (work / "hook.ass").write_text(
                ass_document(ordered, timeline, size=size), encoding="utf-8"
            )
            ass_file = "hook.ass"
        graph = filtergraph(
            ordered,
            duration_s=timeline.video.duration_s,
            has_audio=has_audio,
            size=size,
            fps=fps,
            ass_file=ass_file,
            scale_to=size,
        )
        args = ["-hide_banner", "-nostdin", "-y", *input_args(src.resolve())]
        args += ["-filter_complex", graph, "-map", "[vout]"]
        if has_audio:
            args += ["-map", "[aout]", "-c:a", "aac", "-b:a", "128k"]
        if length_s is not None:
            args += ["-t", f"{length_s:.3f}"]
        crf, preset = ("28", "veryfast") if proxy else ("20", "medium")
        partial = work / "out.mp4"
        args += ["-c:v", "libx264", "-preset", preset, "-crf", crf]
        args += ["-movflags", "+faststart", str(partial)]
        run_tool("ffmpeg", args, timeout_s=timeout_s, cwd=work)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(partial), out)
    return out
