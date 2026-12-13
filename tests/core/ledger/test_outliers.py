"""Personal baseline (research idea, M12): the creator's own outliers among measured Shorts."""

from __future__ import annotations

import uuid

import pytest

from hooklab_core.ledger.outliers import MIN_POSTS, Post, own_outliers


def _posts(values: list[float]) -> list[Post]:
    return [Post(entry_id=uuid.uuid4(), title=f"Short {i}", value=v) for i, v in enumerate(values)]


def test_too_few_posts_gives_no_outliers_and_says_how_many_are_needed() -> None:
    result = own_outliers(_posts([0.5] * (MIN_POSTS - 1)))
    assert result.status == "not_enough_posts"
    assert result.n == MIN_POSTS - 1
    assert result.needed == MIN_POSTS
    assert result.median is None
    assert result.above == []
    assert result.below == []


def test_outliers_are_far_from_the_creators_own_median_on_both_sides() -> None:
    values = [0.50, 0.52, 0.48, 0.51, 0.49, 0.50, 0.53, 0.47, 0.80, 0.20]
    result = own_outliers(_posts(values))
    assert result.status == "ok"
    assert result.median == pytest.approx(0.50)
    assert [o.title for o in result.above] == ["Short 8"]
    assert [o.title for o in result.below] == ["Short 9"]
    assert result.above[0].robust_z > 2
    assert result.below[0].robust_z < -2
    assert result.above[0].value == pytest.approx(0.80)


def test_identical_results_have_no_outliers() -> None:
    result = own_outliers(_posts([0.4] * 10))
    assert result.status == "ok"
    assert result.above == []
    assert result.below == []


def test_outliers_are_ordered_by_distance_and_unmeasured_posts_are_ignored() -> None:
    values = [0.5, 0.5, 0.51, 0.49, 0.5, 0.52, 0.48, 0.5, 0.9, 0.7, float("nan")]
    result = own_outliers(_posts(values))
    assert result.n == 10
    assert [o.title for o in result.above] == ["Short 8", "Short 9"]
