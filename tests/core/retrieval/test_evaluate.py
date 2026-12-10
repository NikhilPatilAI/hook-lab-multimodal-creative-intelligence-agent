"""Retrieval eval maths: ranks with ties, Spearman, bootstrap intervals, known-item metrics."""

from __future__ import annotations

import random

import pytest

from hooklab_core.retrieval.evaluate import (
    bootstrap_ci,
    known_item_metrics,
    neighbour_correlation,
    rankdata,
    spearman,
)


def test_rankdata_averages_ties() -> None:
    assert rankdata([10.0, 30.0, 20.0, 20.0]) == [1.0, 4.0, 2.5, 2.5]


def test_spearman_of_monotone_and_reversed_series() -> None:
    xs = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert spearman(xs, [x * x for x in xs]) == pytest.approx(1.0)
    assert spearman(xs, [-x for x in xs]) == pytest.approx(-1.0)


def test_spearman_of_a_constant_series_is_zero() -> None:
    assert spearman([1.0, 2.0, 3.0], [5.0, 5.0, 5.0]) == 0.0


def test_bootstrap_ci_brackets_the_estimate_and_is_reproducible() -> None:
    rng = random.Random(1)
    xs = [rng.random() for _ in range(200)]
    pairs = [(x, x + rng.gauss(0, 0.3)) for x in xs]
    lo, hi = bootstrap_ci(pairs, n=300, seed=7)
    estimate = spearman([a for a, _ in pairs], [b for _, b in pairs])
    assert lo < estimate < hi
    assert bootstrap_ci(pairs, n=300, seed=7) == (lo, hi)


def test_known_item_metrics() -> None:
    metrics = known_item_metrics([1, 2, None, 4])
    assert metrics == {
        "queries": 4,
        "recall_at_1": 0.25,
        "recall_at_3": 0.5,
        "mrr": pytest.approx((1 + 0.5 + 0 + 0.25) / 4),
    }


def test_neighbour_correlation_finds_signal_and_random_finds_less() -> None:
    rng = random.Random(3)
    queries = [rng.random() for _ in range(150)]
    # Neighbours whose labels track the query's label, plus noise.
    neighbours = [[q + rng.gauss(0, 0.1) for _ in range(3)] for q in queries]
    shuffled = neighbours[:]
    rng.shuffle(shuffled)
    real = neighbour_correlation(queries, neighbours, n_boot=200)
    random_ = neighbour_correlation(queries, shuffled, n_boot=200)
    assert real["spearman"] > 0.8
    assert real["ci_low"] > random_["ci_high"]
