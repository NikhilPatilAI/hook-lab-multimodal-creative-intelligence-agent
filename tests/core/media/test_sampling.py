"""Frame sampling: 4 fps for the first 5 seconds, 1 fps after (spec, job pipeline)."""

from __future__ import annotations

from itertools import pairwise

import pytest
from hypothesis import given
from hypothesis import strategies as st

from hooklab_core.media.sampling import DENSE_FPS, DENSE_UNTIL_S, SPARSE_FPS, sample_times


def test_defaults_match_the_spec() -> None:
    assert (DENSE_FPS, DENSE_UNTIL_S, SPARSE_FPS) == (4.0, 5.0, 1.0)


def test_four_fps_for_the_hook_then_one_fps() -> None:
    times = sample_times(8.0)
    assert times[:20] == [i * 0.25 for i in range(20)]
    assert times[20:] == [5.0, 6.0, 7.0]


def test_short_video_is_sampled_densely_only() -> None:
    assert sample_times(1.0) == [0.0, 0.25, 0.5, 0.75]


def test_empty_video_has_no_samples() -> None:
    assert sample_times(0.0) == []


@given(st.floats(min_value=0.01, max_value=180.0, allow_nan=False))
def test_samples_increase_and_stay_inside_the_video(duration: float) -> None:
    times = sample_times(duration)
    assert times[0] == 0.0
    assert all(0.0 <= t < duration for t in times)
    for a, b in pairwise(times):
        assert b - a == pytest.approx(0.25 if b <= 5.0 else 1.0)
