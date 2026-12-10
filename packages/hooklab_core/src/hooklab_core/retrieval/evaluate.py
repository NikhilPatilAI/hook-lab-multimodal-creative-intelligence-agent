"""Retrieval eval maths, without SciPy: ranks, Spearman, bootstrap intervals and known-item
metrics. ``scripts/eval_retrieval.py`` runs them against Postgres and writes the results."""

from __future__ import annotations

import random
from collections.abc import Sequence


def rankdata(values: Sequence[float]) -> list[float]:
    """1-based ranks; tied values share the average of their ranks."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        average = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = average
        i = j + 1
    return ranks


def spearman(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Spearman's rank correlation; 0.0 when either series is constant."""
    if len(xs) != len(ys):
        raise ValueError("series differ in length")
    rx, ry = rankdata(xs), rankdata(ys)
    n = len(rx)
    if n < 2:
        return 0.0
    mx, my = sum(rx) / n, sum(ry) / n
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry, strict=True))
    vx = sum((a - mx) ** 2 for a in rx)
    vy = sum((b - my) ** 2 for b in ry)
    if vx == 0.0 or vy == 0.0:
        return 0.0
    return float(cov / (vx * vy) ** 0.5)


def bootstrap_ci(
    pairs: Sequence[tuple[float, float]], *, n: int = 1000, seed: int = 0, level: float = 0.95
) -> tuple[float, float]:
    """Percentile bootstrap interval of Spearman over resampled pairs."""
    rng = random.Random(seed)  # noqa: S311 (resampling, not security)
    stats: list[float] = []
    for _ in range(n):
        sample = [pairs[rng.randrange(len(pairs))] for _ in pairs]
        stats.append(spearman([a for a, _ in sample], [b for _, b in sample]))
    stats.sort()
    tail = (1.0 - level) / 2.0
    lo = stats[int(tail * (n - 1))]
    hi = stats[int((1.0 - tail) * (n - 1))]
    return lo, hi


def neighbour_correlation(
    query_labels: Sequence[float],
    neighbour_labels: Sequence[Sequence[float]],
    *,
    n_boot: int = 1000,
    seed: int = 0,
) -> dict[str, float]:
    """Does similar-by-search mean similar-by-outcome? Spearman between each query's label and
    the mean label of its neighbours, with a bootstrap interval. Queries without neighbours are
    left out."""
    pairs = [
        (q, sum(ns) / len(ns)) for q, ns in zip(query_labels, neighbour_labels, strict=True) if ns
    ]
    if len(pairs) < 3:
        return {"queries": float(len(pairs)), "spearman": 0.0, "ci_low": 0.0, "ci_high": 0.0}
    estimate = spearman([a for a, _ in pairs], [b for _, b in pairs])
    lo, hi = bootstrap_ci(pairs, n=n_boot, seed=seed)
    return {"queries": float(len(pairs)), "spearman": estimate, "ci_low": lo, "ci_high": hi}


def known_item_metrics(ranks: Sequence[int | None]) -> dict[str, float]:
    """Recall at 1 and 3 and mean reciprocal rank; ``None`` means the item was not found."""
    n = len(ranks)
    if n == 0:
        return {"queries": 0, "recall_at_1": 0.0, "recall_at_3": 0.0, "mrr": 0.0}
    return {
        "queries": n,
        "recall_at_1": sum(1 for r in ranks if r is not None and r <= 1) / n,
        "recall_at_3": sum(1 for r in ranks if r is not None and r <= 3) / n,
        "mrr": sum(1.0 / r for r in ranks if r is not None) / n,
    }
