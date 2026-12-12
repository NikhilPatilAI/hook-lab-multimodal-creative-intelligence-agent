"""Watch ratio at 5 s from a YouTube Analytics retention report (F6).

The report has one row per elapsed ratio of the video (0.01 to 1.00) with ``audienceWatchRatio``:
how many times that moment was watched per view. On Shorts it can exceed 1 when viewers replay,
so this is a watch ratio, never a share of viewers.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise
from typing import Final

HOOK_SECONDS: Final = 5.0


def watch_ratio_at(
    rows: Sequence[tuple[float, float]], *, duration_s: float, at_s: float = HOOK_SECONDS
) -> float | None:
    """Linear interpolation of the watch ratio at ``at_s``. None for videos not longer than it."""
    if not rows or duration_s <= at_s:
        return None
    points = sorted(rows)
    target = at_s / duration_s
    if target <= points[0][0]:
        return float(points[0][1])
    for (x0, y0), (x1, y1) in pairwise(points):
        if x0 <= target <= x1:
            if x1 == x0:
                return float(y0)
            return float(y0 + (y1 - y0) * (target - x0) / (x1 - x0))
    return float(points[-1][1])
