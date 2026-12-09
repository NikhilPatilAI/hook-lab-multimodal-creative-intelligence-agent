"""Which frames to look at: dense in the hook, sparse after it.

Spec: 4 fps for 0 to 5 s, 1 fps after.
"""

from __future__ import annotations

from typing import Final

DENSE_FPS: Final = 4.0
DENSE_UNTIL_S: Final = 5.0
SPARSE_FPS: Final = 1.0


def sample_times(
    duration_s: float,
    *,
    dense_fps: float = DENSE_FPS,
    dense_until_s: float = DENSE_UNTIL_S,
    sparse_fps: float = SPARSE_FPS,
) -> list[float]:
    """Sample timestamps in seconds, strictly increasing and inside ``[0, duration)``."""
    times: list[float] = []
    if duration_s <= 0:
        return times
    dense_end = min(duration_s, dense_until_s)
    k = 0
    while (t := round(k / dense_fps, 6)) < dense_end:
        times.append(t)
        k += 1
    j = 0
    while (t := round(dense_until_s + j / sparse_fps, 6)) < duration_s:
        times.append(t)
        j += 1
    return times
