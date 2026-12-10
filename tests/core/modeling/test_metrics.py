"""Evaluation metrics, bootstrap intervals and split conformal intervals."""

from __future__ import annotations

import math

import numpy as np
import pytest
from scipy import stats

from hooklab_core.modeling.conformal import conformal_halfwidth, coverage
from hooklab_core.modeling.metrics import bootstrap_ci, krcc, plcc, rmse, srocc, summarize


def test_metrics_match_scipy_and_definitions() -> None:
    rng = np.random.default_rng(0)
    y = rng.random(200)
    p = y + rng.normal(0, 0.2, 200)
    assert srocc(y, p) == pytest.approx(stats.spearmanr(y, p).statistic)
    assert plcc(y, p) == pytest.approx(stats.pearsonr(y, p).statistic)
    assert krcc(y, p) == pytest.approx(stats.kendalltau(y, p).statistic)
    assert rmse(y, p) == pytest.approx(math.sqrt(float(np.mean((y - p) ** 2))))


def test_a_perfect_ranking_scores_one() -> None:
    y = np.arange(50.0)
    assert srocc(y, y * 3 + 1) == pytest.approx(1.0)
    assert krcc(y, -y) == pytest.approx(-1.0)


def test_a_constant_prediction_has_no_rank_correlation() -> None:
    y = np.arange(50.0)
    assert math.isnan(srocc(y, np.full(50, 0.5)))


def test_bootstrap_interval_contains_the_point_and_is_reproducible() -> None:
    rng = np.random.default_rng(1)
    y = rng.random(300)
    p = y + rng.normal(0, 0.3, 300)
    point, low, high = bootstrap_ci(srocc, y, p, resamples=1000, seed=7)
    assert low < point < high
    assert (point, low, high) == bootstrap_ci(srocc, y, p, resamples=1000, seed=7)


def test_summarize_reports_every_metric_with_an_interval() -> None:
    rng = np.random.default_rng(2)
    y = rng.random(100)
    out = summarize(y, y + rng.normal(0, 0.1, 100), resamples=200, seed=0)
    assert set(out) == {"n", "srocc", "plcc", "krcc", "rmse"}
    assert out["n"] == 100
    for name in ("srocc", "plcc", "krcc", "rmse"):
        assert set(out[name]) == {"value", "ci_low", "ci_high"}


def test_conformal_halfwidth_is_the_finite_sample_quantile() -> None:
    residuals = np.arange(1.0, 20.0)  # 19 calibration points
    # ceil((19 + 1) * 0.9) = 18th smallest residual
    assert conformal_halfwidth(residuals, alpha=0.1) == 18.0


def test_conformal_with_too_few_points_is_infinite() -> None:
    assert conformal_halfwidth(np.array([1.0, 2.0]), alpha=0.1) == math.inf


def test_conformal_covers_about_ninety_percent_on_exchangeable_data() -> None:
    rng = np.random.default_rng(3)
    noise = rng.normal(0, 1, 4000)
    half = conformal_halfwidth(np.abs(noise[:2000]), alpha=0.1)
    covered = coverage(np.zeros(2000), noise[2000:], half)
    assert 0.87 <= covered <= 0.93
