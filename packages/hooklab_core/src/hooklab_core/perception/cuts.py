"""Scene cut detection on soft binned HSV histograms with an adaptive threshold.

We do not use PySceneDetect: it depends on the GUI build of OpenCV, which clashes with the headless
build that RapidOCR needs (ADR 0003). The method: per frame, a soft binned histogram of hue,
saturation and value (soft bins make gradual fades move mass smoothly instead of in jumps); the
total variation distance to the previous frame; a cut where that distance is both above an
absolute floor and several times the local median (so busy handheld footage does not fire).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

import cv2
import numpy as np
from numpy.typing import NDArray

CUT_MIN_DISTANCE: Final = 0.25
CUT_RATIO: Final = 2.5
CUT_CONTEXT_FRAMES: Final = 15
CUT_MIN_GAP_S: Final = 0.25

_H_BINS: Final = 32
_S_BINS: Final = 16
_V_BINS: Final = 16


def _soft_hist(
    values: NDArray[np.uint8], bins: int, max_value: float, *, circular: bool
) -> NDArray[np.float64]:
    pos = values.astype(np.float64).ravel() * bins / max_value - 0.5
    lo_f = np.floor(pos)
    frac = pos - lo_f
    lo = lo_f.astype(np.int64)
    hi = lo + 1
    if circular:
        lo %= bins
        hi %= bins
    else:
        lo = np.clip(lo, 0, bins - 1)
        hi = np.clip(hi, 0, bins - 1)
    hist = np.bincount(lo, weights=1.0 - frac, minlength=bins) + np.bincount(
        hi, weights=frac, minlength=bins
    )
    return np.asarray(hist / max(1, values.size), dtype=np.float64)


def hsv_histogram(rgb: NDArray[np.uint8]) -> NDArray[np.float64]:
    """A 64 bin colour signature that sums to 1 (hue, saturation and value weighted equally)."""
    hsv = np.asarray(cv2.cvtColor(np.ascontiguousarray(rgb), cv2.COLOR_RGB2HSV), dtype=np.uint8)
    parts = (
        _soft_hist(hsv[..., 0], _H_BINS, 180.0, circular=True),
        _soft_hist(hsv[..., 1], _S_BINS, 256.0, circular=False),
        _soft_hist(hsv[..., 2], _V_BINS, 256.0, circular=False),
    )
    return np.concatenate(parts) / 3.0


def histogram_distance(a: NDArray[np.float64], b: NDArray[np.float64]) -> float:
    """Total variation distance between two signatures, from 0 (same) to 1 (disjoint)."""
    return float(0.5 * np.abs(a - b).sum())


def detect_cuts(
    distances: Sequence[float],
    times: Sequence[float],
    *,
    min_distance: float = CUT_MIN_DISTANCE,
    ratio: float = CUT_RATIO,
    context: int = CUT_CONTEXT_FRAMES,
    min_gap_s: float = CUT_MIN_GAP_S,
) -> list[float]:
    """Cut times (the first frame of each new shot).

    ``distances[i]`` is the distance between frame ``i - 1`` and frame ``i``; ``distances[0]`` is
    ignored. Spikes closer together than ``min_gap_s`` count once.
    """
    if len(distances) != len(times):
        raise ValueError("distances and times must have the same length")
    d = np.asarray(distances, dtype=np.float64)
    cuts: list[float] = []
    last = -np.inf
    for i in range(1, len(d)):
        lo, hi = max(1, i - context), min(len(d), i + context + 1)
        neighbours = np.concatenate([d[lo:i], d[i + 1 : hi]])
        base = float(np.median(neighbours)) if neighbours.size else 0.0
        if d[i] >= max(min_distance, ratio * base) and times[i] - last >= min_gap_s:
            cuts.append(times[i])
            last = times[i]
    return cuts
