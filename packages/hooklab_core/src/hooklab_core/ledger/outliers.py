"""Personal baseline (research idea, M12): which of the creator's own Shorts held viewers far
better or worse than their usual, from the measured watch ratio at 5 s.

A post is an outlier when its robust z score (distance from the creator's own median, in units of
1.4826 times the median absolute deviation) is beyond ``THRESHOLD``. Medians, not means, so one
viral post does not move the baseline. Under ``MIN_POSTS`` measured posts there is no baseline,
only how many more are needed. This compares the creator with themself; it says nothing about why.
"""

from __future__ import annotations

import math
import statistics
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Final, Literal

MIN_POSTS: Final = 8
THRESHOLD: Final = 2.0
_MAD_SCALE: Final = 1.4826  # makes the MAD comparable to a standard deviation for normal data


@dataclass(frozen=True, slots=True)
class Post:
    entry_id: uuid.UUID
    title: str
    value: float


@dataclass(frozen=True, slots=True)
class Outlier:
    entry_id: uuid.UUID
    title: str
    value: float
    robust_z: float


@dataclass(frozen=True, slots=True)
class OwnOutliers:
    status: Literal["ok", "not_enough_posts"]
    n: int
    needed: int
    median: float | None = None
    above: list[Outlier] = field(default_factory=list)
    below: list[Outlier] = field(default_factory=list)


def own_outliers(posts: Sequence[Post], *, threshold: float = THRESHOLD) -> OwnOutliers:
    measured = [p for p in posts if math.isfinite(p.value)]
    if len(measured) < MIN_POSTS:
        return OwnOutliers(status="not_enough_posts", n=len(measured), needed=MIN_POSTS)
    values = [p.value for p in measured]
    median = statistics.median(values)
    spread = _MAD_SCALE * statistics.median(abs(v - median) for v in values)
    if spread == 0:
        return OwnOutliers(status="ok", n=len(measured), needed=MIN_POSTS, median=median)
    scored = [
        Outlier(
            entry_id=p.entry_id, title=p.title, value=p.value, robust_z=(p.value - median) / spread
        )
        for p in measured
    ]
    return OwnOutliers(
        status="ok",
        n=len(measured),
        needed=MIN_POSTS,
        median=median,
        above=sorted((o for o in scored if o.robust_z > threshold), key=lambda o: -o.robust_z),
        below=sorted((o for o in scored if o.robust_z < -threshold), key=lambda o: o.robust_z),
    )
