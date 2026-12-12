"""Arena statistics: Bradley-Terry strengths, Krippendorff's alpha, votes needed (no database)."""

from __future__ import annotations

import math

import pytest

from hooklab_core.arena.stats import (
    MIN_VOTERS,
    Vote,
    beat_original,
    bradley_terry,
    krippendorff_alpha_nominal,
    pair_agreement,
    votes_needed,
)

# Krippendorff (2011), "Computing Krippendorff's Alpha-Reliability", section C: 4 observers,
# 12 units, values 1 to 5, missing entries as None. Nominal alpha is 0.743.
_KRIPPENDORFF_2011 = [
    [1, 1, None, 1],
    [2, 2, 3, 2],
    [3, 3, 3, 3],
    [3, 3, 3, 3],
    [2, 2, 2, 2],
    [1, 2, 3, 4],
    [4, 4, 4, 4],
    [1, 1, 2, 1],
    [2, 2, 2, 2],
    [None, 5, 5, 5],
    [None, None, 1, 1],
    [None, 3, None, None],
]


def test_krippendorff_matches_the_published_worked_example() -> None:
    alpha = krippendorff_alpha_nominal(_KRIPPENDORFF_2011)
    assert alpha is not None
    assert round(alpha, 3) == 0.743


def test_krippendorff_is_one_for_perfect_agreement_and_none_without_pairable_values() -> None:
    assert krippendorff_alpha_nominal([[1, 1], [2, 2, 2], [1, 1]]) == pytest.approx(1.0)
    assert krippendorff_alpha_nominal([[1], [2], [None, 3]]) is None
    # Every value the same: no disagreement possible, alpha is undefined.
    assert krippendorff_alpha_nominal([[1, 1], [1, 1]]) is None


def test_pair_agreement_uses_only_pairs_with_two_or_more_votes() -> None:
    votes = [
        Vote(voter="a", left=0, right=1, winner=1),
        Vote(voter="b", left=1, right=0, winner=1),
        Vote(voter="c", left=0, right=1, winner=1),
        Vote(voter="a", left=0, right=2, winner=0),
        Vote(voter="b", left=2, right=0, winner=2),
        Vote(voter="a", left=1, right=2, winner=2),  # alone on its pair: not a unit
    ]
    alpha, units = pair_agreement(votes)
    assert units == 2
    assert alpha is not None
    assert -1.0 <= alpha <= 1.0


def test_bradley_terry_ranks_the_item_that_wins_more() -> None:
    votes = [Vote("v1", 0, 1, 1), Vote("v2", 0, 1, 1), Vote("v3", 1, 0, 1), Vote("v4", 0, 1, 0)]
    strengths = bradley_terry(2, votes)
    assert strengths[1] > strengths[0]
    assert sum(strengths) == pytest.approx(2.0)
    # P(1 beats 0) under the model, pulled toward a coin flip by the half pseudo-win each way.
    p = strengths[1] / (strengths[0] + strengths[1])
    assert p == pytest.approx((3 + 0.5) / (4 + 1), abs=1e-6)


def test_bradley_terry_stays_finite_on_a_sweep_and_handles_no_votes() -> None:
    sweep = [Vote(f"v{i}", 0, 1, 0) for i in range(10)]
    strengths = bradley_terry(3, sweep)
    assert all(math.isfinite(s) and s > 0 for s in strengths)
    assert strengths[0] > strengths[1]
    assert bradley_terry(3, []) == pytest.approx([1.0, 1.0, 1.0])


def test_beat_original_reports_a_chance_with_an_interval_from_resampled_voters() -> None:
    votes = [Vote(f"v{i}", 0, 1, 1) for i in range(30)] + [
        Vote(f"w{i}", 1, 0, 0) for i in range(10)
    ]
    rows = beat_original(2, votes, original=0, resamples=500, seed=0)
    assert [r.item for r in rows] == [1]
    row = rows[0]
    assert row.votes == 40
    assert 0.6 < row.chance < 0.8
    assert row.ci_low is not None
    assert row.ci_high is not None
    assert row.ci_low < row.chance < row.ci_high


def test_beat_original_has_no_interval_without_direct_votes() -> None:
    rows = beat_original(3, [Vote("v", 0, 1, 1)], original=0, resamples=100, seed=0)
    by_item = {r.item: r for r in rows}
    assert by_item[2].votes == 0
    assert by_item[2].ci_low is None


def test_beat_original_has_no_interval_until_enough_people_compared_it_directly() -> None:
    # One voter resampled can only give a zero-width interval: that would overclaim.
    one = beat_original(2, [Vote("v", 0, 1, 0)], original=0, resamples=100, seed=0)
    assert one[0].votes == 1
    assert one[0].ci_low is None
    assert one[0].ci_high is None
    few = [Vote(f"v{i}", 0, 1, 1) for i in range(MIN_VOTERS - 1)]
    assert beat_original(2, few, original=0, resamples=100, seed=0)[0].ci_low is None
    enough = [*few, Vote("last", 1, 0, 0)]
    assert beat_original(2, enough, original=0, resamples=100, seed=0)[0].ci_low is not None


def test_votes_needed_for_a_sixty_forty_preference() -> None:
    assert votes_needed(0.6) == 97
    assert votes_needed(0.55) > votes_needed(0.6)
    with pytest.raises(ValueError, match="between"):
        votes_needed(0.5)
