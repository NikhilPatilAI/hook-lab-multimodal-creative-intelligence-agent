"""The 0.5 second window grid that the Attention Risk Timeline is built on."""

from __future__ import annotations

import math
from itertools import pairwise

import pytest
from hypothesis import given
from hypothesis import strategies as st

from hooklab_core.perception.windows import HOOK_HORIZON_S, WINDOW_S, window_grid, window_index


def test_spec_constants() -> None:
    assert (HOOK_HORIZON_S, WINDOW_S) == (5.0, 0.5)


def test_full_grid_has_ten_half_second_windows() -> None:
    spans = window_grid(12.0)
    assert len(spans) == 10
    assert (spans[0].start, spans[0].end) == (0.0, 0.5)
    assert (spans[-1].start, spans[-1].end) == (4.5, 5.0)
    assert [s.index for s in spans] == list(range(10))
    assert spans[3].center == pytest.approx(1.75)


def test_short_video_truncates_the_last_window() -> None:
    spans = window_grid(4.2)
    assert len(spans) == 9
    assert spans[-1].start == 4.0
    assert spans[-1].end == pytest.approx(4.2)


def test_zero_duration_is_rejected() -> None:
    with pytest.raises(ValueError, match="duration"):
        window_grid(0.0)


@given(st.floats(min_value=0.05, max_value=200.0, allow_nan=False))
def test_grid_is_contiguous_and_covers_the_hook(duration: float) -> None:
    spans = window_grid(duration)
    covered = min(duration, HOOK_HORIZON_S)
    assert spans[0].start == 0.0
    assert spans[-1].end == pytest.approx(covered)
    for a, b in pairwise(spans):
        assert a.end == b.start
    assert all(0 < s.end - s.start <= WINDOW_S + 1e-9 for s in spans)
    assert len(spans) == math.ceil(covered / WINDOW_S - 1e-9)


@given(st.floats(min_value=0.0, max_value=4.999, allow_nan=False))
def test_window_index_finds_the_containing_window(t: float) -> None:
    span = window_grid(10.0)[window_index(t)]
    assert span.start <= t < span.end
