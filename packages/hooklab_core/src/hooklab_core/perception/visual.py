"""Visual signals from a low resolution, full frame rate pass: motion, brightness, colour, cuts."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from numpy.typing import NDArray

from hooklab_core.media.ffmpeg import QUIET, input_args, iter_raw_frames
from hooklab_core.perception.cuts import detect_cuts, histogram_distance, hsv_histogram
from hooklab_core.perception.schema import VisualResult, VisualWindow
from hooklab_core.perception.windows import window_grid

LOWRES_LONG_SIDE = 160
VERSION = "visual-1"


def to_gray(rgb: NDArray[np.uint8]) -> NDArray[np.uint8]:
    return np.asarray(cv2.cvtColor(np.ascontiguousarray(rgb), cv2.COLOR_RGB2GRAY), dtype=np.uint8)


def motion_energy(prev_gray: NDArray[np.uint8], gray: NDArray[np.uint8]) -> float:
    """Mean absolute pixel change between two grayscale frames, from 0 (still) to 1."""
    if prev_gray.shape != gray.shape:
        raise ValueError("frames must have the same shape")
    diff = np.abs(prev_gray.astype(np.int16) - gray.astype(np.int16))
    return float(diff.mean() / 255.0)


def brightness(gray: NDArray[np.uint8]) -> float:
    """Mean luma from 0 (black) to 1 (white)."""
    return float(gray.mean() / 255.0)


def colorfulness(rgb: NDArray[np.uint8]) -> float:
    """Hasler and Suesstrunk (2003) colourfulness: 0 for gray, above 100 for very colourful."""
    f = rgb.astype(np.float64)
    rg = f[..., 0] - f[..., 1]
    yb = 0.5 * (f[..., 0] + f[..., 1]) - f[..., 2]
    std_root = float(np.hypot(rg.std(), yb.std()))
    mean_root = float(np.hypot(rg.mean(), yb.mean()))
    return std_root + 0.3 * mean_root


def lowres_size(width: int, height: int, long_side: int = LOWRES_LONG_SIDE) -> tuple[int, int]:
    """Even dimensions with the long side at ``long_side`` pixels."""
    scale = long_side / max(width, height)
    w = max(2, round(width * scale / 2) * 2)
    h = max(2, round(height * scale / 2) * 2)
    return w, h


def analyse_visual(
    proxy: Path, width: int, height: int, duration_s: float, fps: float, *, timeout_s: float
) -> VisualResult:
    """Decode every frame of the proxy at low resolution and summarise it per window."""
    lw, lh = lowres_size(width, height)
    args = [
        *QUIET,
        *input_args(proxy),
        "-vf",
        f"scale={lw}:{lh}:flags=area",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-",
    ]
    spans = window_grid(duration_s)
    sums = np.zeros((len(spans), 3))
    counts = np.zeros(len(spans))
    times: list[float] = []
    distances: list[float] = []
    motion_total = 0.0
    prev_gray: NDArray[np.uint8] | None = None
    prev_hist: NDArray[np.float64] | None = None
    for i, frame in enumerate(iter_raw_frames(args, lw, lh, timeout_s=timeout_s)):
        t = i / fps
        gray = to_gray(frame)
        hist = hsv_histogram(frame)
        motion = 0.0 if prev_gray is None else motion_energy(prev_gray, gray)
        distances.append(0.0 if prev_hist is None else histogram_distance(prev_hist, hist))
        times.append(t)
        motion_total += motion
        idx = int(t // 0.5)
        if idx < len(spans) and t < spans[-1].end:
            sums[idx] += (motion, brightness(gray), colorfulness(frame))
            counts[idx] += 1
        prev_gray, prev_hist = gray, hist
    if not times:
        raise ValueError("the proxy video has no decodable frames")
    windows = []
    for k in range(len(spans)):
        m, b, c = (sums[k] / counts[k]) if counts[k] else (0.0, 0.0, 0.0)
        windows.append(
            VisualWindow(
                motion=min(1.0, float(m)), brightness=min(1.0, float(b)), colorfulness=float(c)
            )
        )
    return VisualResult(
        analysed_fps=fps,
        windows=windows,
        cuts=detect_cuts(distances, times),
        mean_motion=min(1.0, motion_total / max(1, len(times) - 1)),
    )
