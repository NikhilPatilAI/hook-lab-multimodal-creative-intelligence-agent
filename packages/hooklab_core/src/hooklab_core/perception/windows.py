"""The window grid of the Attention Risk Timeline: the first 5 seconds in 0.5 second steps."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Final

HOOK_HORIZON_S: Final = 5.0
WINDOW_S: Final = 0.5


@dataclass(frozen=True, slots=True)
class WindowSpan:
    """A half open interval ``[start, end)`` in seconds, numbered from 0."""

    index: int
    start: float
    end: float

    @property
    def center(self) -> float:
        return (self.start + self.end) / 2


def window_grid(
    duration_s: float, *, horizon_s: float = HOOK_HORIZON_S, step_s: float = WINDOW_S
) -> list[WindowSpan]:
    """Windows covering ``[0, min(duration, horizon))``; the last one is shorter for short clips."""
    if not duration_s > 0:
        raise ValueError(f"duration must be positive, got {duration_s!r}")
    covered = min(duration_s, horizon_s)
    count = math.ceil(covered / step_s - 1e-9)
    spans: list[WindowSpan] = []
    for i in range(count):
        start = round(i * step_s, 9)
        end = covered if i == count - 1 else round((i + 1) * step_s, 9)
        spans.append(WindowSpan(i, start, end))
    return spans


def window_index(t: float, *, step_s: float = WINDOW_S) -> int:
    """Index of the window that contains time ``t``."""
    return max(0, math.floor(t / step_s))
