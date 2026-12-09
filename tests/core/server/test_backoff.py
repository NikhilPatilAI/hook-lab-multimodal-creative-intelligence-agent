"""Retry delays grow exponentially and stop at the cap."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from hooklab_core.queue import backoff_seconds


@pytest.mark.parametrize(("attempt", "expected"), [(1, 10.0), (2, 20.0), (3, 40.0), (7, 600.0)])
def test_backoff_doubles_until_the_cap(attempt: int, expected: float) -> None:
    assert backoff_seconds(attempt, base=10.0, cap=600.0) == expected


@given(st.integers(min_value=1, max_value=10_000))
def test_backoff_is_bounded_and_positive(attempt: int) -> None:
    delay = backoff_seconds(attempt, base=5.0, cap=300.0)
    assert 5.0 <= delay <= 300.0


def test_backoff_rejects_attempt_zero() -> None:
    with pytest.raises(ValueError):
        backoff_seconds(0, base=5.0, cap=300.0)
