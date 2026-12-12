"""Arena statistics (F7).

* Bradley-Terry strengths by the MM algorithm (Hunter 2004, "MM algorithms for generalized
  Bradley-Terry models"), with half a pseudo-win each way for every compared pair so a sweep
  stays finite. Strengths are normalised to mean 1.
* Each item's chance to beat the original under the fitted model, with a 95% interval from
  resampling voters (a voter's votes stay together).
* Krippendorff's alpha for nominal data (Krippendorff 2011), units = pairs, values = winners.
* Votes needed to tell a preference from a coin flip at 95% (normal approximation).
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np

PSEUDO_WIN: Final = 0.5
_MAX_ITER: Final = 500
_TOL: Final = 1e-10
_Z95: Final = 1.959963984540054


@dataclass(frozen=True, slots=True)
class Vote:
    voter: str
    left: int
    right: int
    winner: int


@dataclass(frozen=True, slots=True)
class BeatRow:
    item: int
    chance: float
    ci_low: float | None
    ci_high: float | None
    votes: int  # direct votes between this item and the original


def _pair(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)


def bradley_terry(n_items: int, votes: Sequence[Vote]) -> list[float]:
    """Strength per item, mean 1. Items with no votes keep strength 1."""
    wins = np.zeros((n_items, n_items))
    for v in votes:
        loser = v.right if v.winner == v.left else v.left
        wins[v.winner, loser] += 1.0
    compared = (wins + wins.T) > 0
    wins = wins + PSEUDO_WIN * compared
    games = wins + wins.T
    total_wins = wins.sum(axis=1)
    strength = np.ones(n_items)
    active = games.sum(axis=1) > 0
    if not active.any():
        return [1.0] * n_items
    for _ in range(_MAX_ITER):
        denom = (games / (strength[:, None] + strength[None, :])).sum(axis=1)
        new = strength.copy()
        new[active] = total_wins[active] / denom[active]
        new[active] *= active.sum() / new[active].sum()
        if np.max(np.abs(new - strength)) < _TOL:
            strength = new
            break
        strength = new
    return [float(s) for s in strength]


def _chance(strengths: Sequence[float], item: int, original: int) -> float:
    return strengths[item] / (strengths[item] + strengths[original])


MIN_VOTERS: Final = 5
"""Distinct people who compared an item with the original directly before it gets an interval."""


def beat_original(
    n_items: int, votes: Sequence[Vote], *, original: int, resamples: int = 1000, seed: int = 0
) -> list[BeatRow]:
    """Each other item's chance to beat ``original``, with a voter bootstrap interval once at least
    ``MIN_VOTERS`` people compared the two directly (fewer cannot support an interval)."""
    fitted = bradley_terry(n_items, votes)
    by_voter: dict[str, list[Vote]] = defaultdict(list)
    for v in votes:
        by_voter[v.voter].append(v)
    voters = list(by_voter)
    rng = np.random.default_rng(seed)
    draws: list[list[float]] = []
    if voters:
        for _ in range(resamples):
            picked = rng.integers(0, len(voters), len(voters))
            sample = [vote for i in picked for vote in by_voter[voters[i]]]
            draws.append(bradley_terry(n_items, sample))
    rows: list[BeatRow] = []
    for item in range(n_items):
        if item == original:
            continue
        pair = _pair(item, original)
        direct = sum(1 for v in votes if _pair(v.left, v.right) == pair)
        people = len({v.voter for v in votes if _pair(v.left, v.right) == pair})
        low = high = None
        if people >= MIN_VOTERS:
            chances = [_chance(d, item, original) for d in draws]
            low, high = (float(x) for x in np.percentile(chances, [2.5, 97.5]))
        rows.append(BeatRow(item, _chance(fitted, item, original), low, high, direct))
    return rows


def krippendorff_alpha_nominal(units: Sequence[Sequence[Hashable | None]]) -> float | None:
    """Nominal alpha over units of coded values (None = missing). None when undefined."""
    coincidence: defaultdict[tuple[Hashable, Hashable], float] = defaultdict(float)
    for unit in units:
        values = [v for v in unit if v is not None]
        m = len(values)
        if m < 2:
            continue
        for i, a in enumerate(values):
            for j, b in enumerate(values):
                if i != j:
                    coincidence[(a, b)] += 1.0 / (m - 1)
    n = sum(coincidence.values())
    if n <= 1:
        return None
    marginals: defaultdict[Hashable, float] = defaultdict(float)
    for (a, _b), count in coincidence.items():
        marginals[a] += count
    # alpha = 1 - D_o / D_e with D_o = observed / n and D_e = (n^2 - sum n_c^2) / (n (n - 1)).
    observed = sum(c for (a, b), c in coincidence.items() if a != b)
    expected = (n * n - sum(m * m for m in marginals.values())) / (n - 1)
    if expected <= 0:
        return None
    return 1.0 - observed / expected


def pair_agreement(votes: Sequence[Vote]) -> tuple[float | None, int]:
    """Alpha with each compared pair as a unit and its winners as the values."""
    by_pair: dict[tuple[int, int], list[int]] = defaultdict(list)
    for v in votes:
        by_pair[_pair(v.left, v.right)].append(v.winner)
    units = [winners for winners in by_pair.values() if len(winners) >= 2]
    return krippendorff_alpha_nominal(units), len(units)


def votes_needed(preference: float, *, z: float = _Z95) -> int:
    """Votes on one pair to tell ``preference`` (for example 0.6) from 0.5 at 95%."""
    if not 0.5 < preference < 1.0:
        raise ValueError("preference must be between 0.5 and 1")
    return math.ceil((z * 0.5 / (preference - 0.5)) ** 2)
