"""Calibration on the creator's own Shorts (F6) and the sample size planner.

Hook Rank is a rank (ADR 0010), so agreement with YouTube is measured by Spearman correlation
between predicted rank and the observed watch ratio at 5 s, with n and a bootstrap 95% interval.
Under ``MIN_POINTS`` there is no number, only "not enough posts yet".
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final, Literal

from hooklab_core.modeling.metrics import bootstrap_ci, srocc

MIN_POINTS: Final = 5
_Z95: Final = 1.959963984540054

Status = Literal["ok", "not_enough", "no_variation"]


@dataclass(frozen=True, slots=True)
class Point:
    rank: float
    observed: float


@dataclass(frozen=True, slots=True)
class Calibration:
    status: Status
    n: int
    rho: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None


def _finite(x: float) -> float | None:
    return None if math.isnan(x) else x


def calibrate(points: Sequence[Point], *, resamples: int = 2000, seed: int = 0) -> Calibration:
    n = len(points)
    if n < MIN_POINTS:
        return Calibration("not_enough", n)
    ranks = [p.rank for p in points]
    observed = [p.observed for p in points]
    if len(set(ranks)) == 1 or len(set(observed)) == 1:
        return Calibration("no_variation", n)
    rho, low, high = bootstrap_ci(srocc, ranks, observed, resamples=resamples, seed=seed)
    return Calibration("ok", n, _finite(rho), _finite(low), _finite(high))


def half_width(n: int, rho: float) -> float | None:
    """Approximate 95% interval half width of Spearman's rho (Bonett and Wright 2000)."""
    if n <= 3:
        return None
    return _Z95 * math.sqrt((1.0 + rho * rho / 2.0) / (n - 3))


def posts_needed(target: float, *, rho: float = 0.0) -> int:
    """Smallest n whose approximate half width is at most ``target``."""
    if target <= 0:
        raise ValueError("target must be positive")
    return 3 + math.ceil((_Z95 / target) ** 2 * (1.0 + rho * rho / 2.0))
