"""Readability of on-screen text: WCAG 2.x relative luminance and contrast ratio."""

from __future__ import annotations

from typing import Final

import cv2
import numpy as np
from numpy.typing import NDArray


def _linearize(channel: float) -> float:
    c = channel / 255.0
    return c / 12.92 if c <= 0.04045 else float(((c + 0.055) / 1.055) ** 2.4)


_LUT: Final = np.array([_linearize(float(v)) for v in range(256)], dtype=np.float64)
_WEIGHTS: Final = np.array([0.2126, 0.7152, 0.0722], dtype=np.float64)


def relative_luminance(rgb: tuple[float, float, float]) -> float:
    """WCAG relative luminance of an sRGB colour given as 0 to 255 channels."""
    r, g, b = (_linearize(float(c)) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(l1: float, l2: float) -> float:
    """WCAG contrast ratio between two relative luminances, from 1 to 21."""
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def luminance_map(rgb: NDArray[np.uint8]) -> NDArray[np.float64]:
    """Per pixel relative luminance of an RGB image."""
    linear = _LUT[rgb]
    return np.asarray(linear @ _WEIGHTS, dtype=np.float64)


def patch_contrast(rgb: NDArray[np.uint8]) -> float:
    """Contrast between text and background inside a text box.

    Otsu's threshold splits the patch's luminance into two classes (text and background, in either
    order); the ratio is taken between the two class means. A flat patch scores 1.
    """
    lum = luminance_map(rgb)
    if lum.size == 0 or float(lum.max() - lum.min()) < 1e-6:
        return 1.0
    lum8 = np.round(lum * 255.0).astype(np.uint8)
    thresh, _ = cv2.threshold(lum8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    upper = lum8 > thresh
    if bool(upper.all()) or not bool(upper.any()):
        return 1.0
    return contrast_ratio(float(lum[upper].mean()), float(lum[~upper].mean()))
