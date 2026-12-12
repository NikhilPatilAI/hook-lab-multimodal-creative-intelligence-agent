"""Ledger arithmetic: watch ratio at 5 s, calibration, the sample size planner (no database)."""

from __future__ import annotations

import math

import pytest

from hooklab_core.ledger.calibration import Point, calibrate, half_width, posts_needed
from hooklab_core.ledger.retention import watch_ratio_at


def _curve(values: list[float]) -> list[tuple[float, float]]:
    """A YouTube retention report: one row per 1% of the video, ratios 0.01 to 1.00."""
    return [(round((i + 1) / len(values), 4), v) for i, v in enumerate(values)]


def test_watch_ratio_interpolates_at_five_seconds() -> None:
    # 20 s Short: 5 s is elapsed ratio 0.25, halfway between the rows at 0.20 and 0.30.
    rows = [(0.1, 1.0), (0.2, 0.8), (0.3, 0.6), (1.0, 0.2)]
    assert watch_ratio_at(rows, duration_s=20.0) == pytest.approx(0.7)


def test_watch_ratio_keeps_replays_above_one() -> None:
    rows = _curve([1.4] * 100)
    assert watch_ratio_at(rows, duration_s=30.0) == pytest.approx(1.4)


def test_watch_ratio_is_none_for_short_or_empty_inputs() -> None:
    assert watch_ratio_at([], duration_s=30.0) is None
    assert watch_ratio_at(_curve([0.9] * 100), duration_s=4.0) is None
    assert watch_ratio_at(_curve([0.9] * 100), duration_s=0.0) is None


def test_watch_ratio_before_the_first_row_uses_the_first_row() -> None:
    # A 10 minute video: 5 s is ratio 0.0083, before the first 1% row.
    rows = [(0.01, 0.95), (0.02, 0.9)]
    assert watch_ratio_at(rows, duration_s=600.0) == pytest.approx(0.95)


def test_calibration_needs_five_pre_registered_points() -> None:
    points = [Point(rank=r, observed=r / 100) for r in (10, 20, 30, 40)]
    result = calibrate(points, resamples=200, seed=0)
    assert result.status == "not_enough"
    assert result.n == 4
    assert result.rho is None


def test_calibration_reports_spearman_with_an_interval() -> None:
    points = [Point(rank=r, observed=(r / 100) ** 2) for r in (5, 15, 25, 35, 45, 55, 65, 75)]
    result = calibrate(points, resamples=500, seed=0)
    assert result.status == "ok"
    assert result.n == 8
    assert result.rho == pytest.approx(1.0)
    assert result.ci_low is not None
    assert result.ci_high is not None
    assert result.ci_low <= result.rho <= result.ci_high


def test_calibration_with_constant_observations_has_no_correlation() -> None:
    points = [Point(rank=r, observed=0.5) for r in (5, 15, 25, 35, 45, 55)]
    result = calibrate(points, resamples=100, seed=0)
    assert result.status == "no_variation"
    assert result.rho is None


def test_half_width_follows_bonett_and_wright() -> None:
    assert half_width(28, 0.0) == pytest.approx(1.96 * math.sqrt(1 / 25), rel=1e-4)
    assert half_width(28, 0.5) == pytest.approx(1.96 * math.sqrt(1.125 / 25), rel=1e-4)
    assert half_width(3, 0.0) is None


def test_posts_needed_brings_the_interval_under_the_target() -> None:
    n = posts_needed(0.2, rho=0.0)
    assert half_width(n, 0.0) <= 0.2  # type: ignore[operator]
    assert half_width(n - 1, 0.0) > 0.2  # type: ignore[operator]
    assert posts_needed(0.2, rho=0.6) > n
