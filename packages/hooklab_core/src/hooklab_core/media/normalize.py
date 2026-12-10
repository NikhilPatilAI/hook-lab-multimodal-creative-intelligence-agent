"""One FFmpeg call turns an upload into the working copies every stage reads.

* ``proxy.mp4``: H.264, short side 720 px (never upscaled), 30 fps, a keyframe every second.
* ``audio.wav``: 16 kHz mono PCM, only when the upload has an audio stream.

FFmpeg applies the display rotation while decoding, so the proxy is upright and its size matches
the probe's display size.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Final

from hooklab_core.media.ffmpeg import QUIET, input_args, run_tool
from hooklab_core.media.probe import ProbeInfo

PROXY_SHORT_SIDE: Final = 720
PROXY_FPS: Final = 30
AUDIO_RATE: Final = 16_000
VERSION: Final = "normalize-1"


@dataclass(frozen=True, slots=True)
class NormalizedMedia:
    proxy: Path
    wav: Path | None
    width: int
    height: int
    fps: float


def _even(value: float) -> int:
    return max(2, round(value / 2) * 2)


def proxy_size(width: int, height: int, short_side: int = PROXY_SHORT_SIDE) -> tuple[int, int]:
    """Scale so the short side is at most ``short_side``; same aspect ratio, even dimensions."""
    scale = min(1.0, short_side / min(width, height))
    if scale >= 1.0:
        return width // 2 * 2, height // 2 * 2
    return _even(width * scale), _even(height * scale)


def normalize(
    src: Path, out_dir: Path, info: ProbeInfo, *, timeout_s: float, family: str | None = None
) -> NormalizedMedia:
    """Proxy video and mono WAV. Pass the upload's sniffed container ``family``."""
    w, h = proxy_size(info.width, info.height)
    proxy = out_dir / "proxy.mp4"
    wav = out_dir / "audio.wav" if info.has_audio else None
    args = [*QUIET, "-y", *input_args(src, family=family), "-map", "0:v:0"]
    args += [
        "-vf",
        f"scale={w}:{h}:flags=bicubic,fps={PROXY_FPS},format=yuv420p",
        "-an",
        "-sn",
        "-dn",
    ]
    args += [
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-g",
        str(PROXY_FPS),
        str(proxy),
    ]
    if wav is not None:
        args += [
            "-map",
            "0:a:0",
            "-vn",
            "-sn",
            "-dn",
            "-ac",
            "1",
            "-ar",
            str(AUDIO_RATE),
            "-c:a",
            "pcm_s16le",
            str(wav),
        ]
    run_tool("ffmpeg", args, timeout_s=timeout_s)
    return NormalizedMedia(proxy=proxy, wav=wav, width=w, height=h, fps=float(PROXY_FPS))
