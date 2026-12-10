"""Evaluation metrics (spec D8): SROCC, PLCC, KRCC, RMSE with bootstrap 95% intervals.

SROCC is the headline: the SnapUGC label is a rank, and the challenge ranks by it.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy import stats

Metric = Callable[[NDArray[np.float64], NDArray[np.float64]], float]


def _arrays(y: ArrayLike, p: ArrayLike) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    a = np.asarray(y, dtype=np.float64)
    b = np.asarray(p, dtype=np.float64)
    if a.shape != b.shape or a.ndim != 1:
        raise ValueError("labels and predictions must be 1-D and the same length")
    return a, b


def _constant(x: NDArray[np.float64]) -> bool:
    return bool(np.all(x == x[0]))


def srocc(y: ArrayLike, p: ArrayLike) -> float:
    a, b = _arrays(y, p)
    if _constant(a) or _constant(b):
        return math.nan
    return float(stats.spearmanr(a, b).statistic)


def plcc(y: ArrayLike, p: ArrayLike) -> float:
    a, b = _arrays(y, p)
    if _constant(a) or _constant(b):
        return math.nan
    return float(stats.pearsonr(a, b).statistic)


def krcc(y: ArrayLike, p: ArrayLike) -> float:
    a, b = _arrays(y, p)
    if _constant(a) or _constant(b):
        return math.nan
    return float(stats.kendalltau(a, b).statistic)


def rmse(y: ArrayLike, p: ArrayLike) -> float:
    a, b = _arrays(y, p)
    return float(np.sqrt(np.mean((a - b) ** 2)))


def bootstrap_ci(
    metric: Metric, y: ArrayLike, p: ArrayLike, *, resamples: int = 1000, seed: int = 0
) -> tuple[float, float, float]:
    """Point value and percentile 95% interval over ``resamples`` paired resamples."""
    a, b = _arrays(y, p)
    rng = np.random.default_rng(seed)
    n = len(a)
    draws = np.array(
        [metric(a[idx], b[idx]) for idx in (rng.integers(0, n, n) for _ in range(resamples))]
    )
    draws = draws[~np.isnan(draws)]
    point = metric(a, b)
    if draws.size == 0:
        return point, math.nan, math.nan
    low, high = np.percentile(draws, [2.5, 97.5])
    return point, float(low), float(high)


def summarize(
    y: ArrayLike, p: ArrayLike, *, resamples: int = 1000, seed: int = 0
) -> dict[str, Any]:
    a, b = _arrays(y, p)
    out: dict[str, Any] = {"n": len(a)}
    metrics: dict[str, Metric] = {"srocc": srocc, "plcc": plcc, "krcc": krcc, "rmse": rmse}
    for name, fn in metrics.items():
        value, low, high = bootstrap_ci(fn, a, b, resamples=resamples, seed=seed)
        out[name] = {"value": value, "ci_low": low, "ci_high": high}
    return out
