"""Scene cut detection on colour histogram distances (our own detector, see ADR 0003)."""

from __future__ import annotations

from itertools import pairwise

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays

from hooklab_core.perception.cuts import (
    CUT_MIN_DISTANCE,
    CUT_MIN_GAP_S,
    detect_cuts,
    histogram_distance,
    hsv_histogram,
)

FPS = 30.0


def _times(n: int) -> list[float]:
    return [i / FPS for i in range(n)]


def test_static_shot_has_no_cuts() -> None:
    assert detect_cuts([0.0] * 90, _times(90)) == []


def test_hard_cut_is_reported_at_the_first_frame_of_the_new_shot() -> None:
    d = [0.01] * 90
    d[45] = 0.9
    assert detect_cuts(d, _times(90)) == [pytest.approx(1.5)]


def test_gradual_fade_is_not_a_cut() -> None:
    d = [0.0] * 30 + [0.06] * 30 + [0.0] * 30
    assert detect_cuts(d, _times(90)) == []


def test_two_spikes_inside_the_minimum_gap_count_once() -> None:
    d = [0.01] * 90
    d[45] = 0.9
    d[47] = 0.9
    assert detect_cuts(d, _times(90)) == [pytest.approx(1.5)]


def test_busy_footage_raises_the_bar() -> None:
    rng = np.random.default_rng(0)
    d = [float(x) for x in 0.25 + 0.05 * rng.random(90)]
    assert detect_cuts(d, _times(90)) == []
    d[45] = 0.95
    assert detect_cuts(d, _times(90)) == [pytest.approx(1.5)]


def test_lengths_must_match() -> None:
    with pytest.raises(ValueError, match="same length"):
        detect_cuts([0.0, 0.5], [0.0])


@given(st.lists(st.floats(min_value=0.0, max_value=1.0), min_size=2, max_size=300))
def test_cut_invariants(d: list[float]) -> None:
    times = _times(len(d))
    cuts = detect_cuts(d, times)
    assert cuts == sorted(cuts)
    assert set(cuts) <= set(times[1:])
    for a, b in pairwise(cuts):
        assert b - a >= CUT_MIN_GAP_S - 1e-9
    for c in cuts:
        assert d[times.index(c)] >= CUT_MIN_DISTANCE


@settings(deadline=None)
@given(arrays(np.uint8, (12, 9, 3)))
def test_histogram_is_a_distribution(img: np.ndarray) -> None:
    h = hsv_histogram(img)
    assert h.ndim == 1
    assert float(h.sum()) == pytest.approx(1.0)
    assert bool((h >= 0).all())


def test_distance_between_identical_and_different_frames() -> None:
    red = np.zeros((16, 16, 3), np.uint8)
    red[..., 0] = 255
    blue = np.zeros((16, 16, 3), np.uint8)
    blue[..., 2] = 255
    assert histogram_distance(hsv_histogram(red), hsv_histogram(red)) == 0.0
    assert histogram_distance(hsv_histogram(red), hsv_histogram(blue)) > 0.3
