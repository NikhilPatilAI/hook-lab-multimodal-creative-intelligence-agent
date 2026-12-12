"""The proof rule (a gain counts only if every ensemble member agrees, beyond measured noise) and
the beam search over single edits and pairs."""

from __future__ import annotations

import pytest

from hooklab_core.surgeon.edits import Edit
from hooklab_core.surgeon.gain import gain, recommendable
from hooklab_core.surgeon.search import Outcome, beam_search


def test_gain_lower_bound_is_the_worst_member_minus_the_noise_margin() -> None:
    g = gain([50.0, 52.0, 48.0], [56.0, 55.0, 53.0], margin=1.5)
    assert g.mean == pytest.approx((6 + 3 + 5) / 3)
    assert g.low == pytest.approx(3.0 - 1.5)
    assert g.high == pytest.approx(6.0 + 1.5)


def test_gain_needs_the_same_members_on_both_sides() -> None:
    with pytest.raises(ValueError, match="members"):
        gain([50.0], [51.0, 52.0], margin=0.0)


def test_only_a_clear_in_distribution_gain_is_recommended() -> None:
    clear = gain([50.0, 50.0], [55.0, 54.0], margin=1.0)
    assert recommendable(clear, out_of_distribution=False)
    assert not recommendable(clear, out_of_distribution=True)
    assert not recommendable(clear, out_of_distribution=None)
    noisy = gain([50.0, 50.0], [55.0, 49.5], margin=1.0)
    assert not recommendable(noisy, out_of_distribution=False)


def _fake_evaluate(values: dict[str, float], calls: list[tuple[str, ...]]):  # type: ignore[no-untyped-def]
    def evaluate(edits: tuple[Edit, ...]) -> Outcome:
        kinds = tuple(e.kind for e in edits)
        calls.append(kinds)
        low = sum(values[k] for k in kinds)
        return Outcome(edits=edits, gain=gain([0.0], [low], margin=0.0), out_of_distribution=False)

    return evaluate


def test_beam_search_expands_the_best_three_singles_into_pairs_once_each() -> None:
    values = {
        "trim_dead_start": 5.0,
        "punch_in": 1.0,
        "word_captions": 2.0,
        "cold_open": -1.0,
        "speed_intro": 0.5,
    }
    cands = [Edit(kind=k) for k in values]  # type: ignore[arg-type]
    calls: list[tuple[str, ...]] = []
    results = beam_search(cands, _fake_evaluate(values, calls), width=3, depth=2)
    singles = [c for c in calls if len(c) == 1]
    pairs = [frozenset(c) for c in calls if len(c) == 2]
    assert len(singles) == 5
    assert len(pairs) == len(set(pairs))  # no pair rendered twice
    assert all(len(c) <= 2 for c in calls)  # the edit cap
    # every pair contains one of the best three singles
    best = {"trim_dead_start", "word_captions", "punch_in"}
    assert all(p & best for p in pairs)
    assert results[0].gain.low == pytest.approx(7.0)  # trim + captions
    assert [r.gain.low for r in results] == sorted((r.gain.low for r in results), reverse=True)


def test_failed_variants_are_kept_out_of_the_beam() -> None:
    calls: list[tuple[str, ...]] = []

    def evaluate(edits: tuple[Edit, ...]) -> Outcome:
        calls.append(tuple(e.kind for e in edits))
        if edits[0].kind == "punch_in":
            return Outcome(edits=edits, gain=None, out_of_distribution=None, error="render failed")
        return Outcome(edits=edits, gain=gain([0.0], [1.0], margin=0.0), out_of_distribution=False)

    results = beam_search([Edit(kind="punch_in"), Edit(kind="word_captions")], evaluate)
    assert ("punch_in", "word_captions") not in calls
    assert results[-1].error == "render failed"
