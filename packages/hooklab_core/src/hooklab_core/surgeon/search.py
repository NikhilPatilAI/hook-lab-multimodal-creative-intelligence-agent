"""Beam search over edits: every single edit, then pairs grown from the best three singles (depth
2, beam width 3). Two edits at most: a cap so the search cannot pile up changes that please the
model more than people (the Goodhart guard in docs/EVALS.md)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from hooklab_core.surgeon.edits import Edit, canonical
from hooklab_core.surgeon.gain import Gain

MAX_EDITS = 2


@dataclass(frozen=True)
class Outcome:
    edits: tuple[Edit, ...]
    gain: Gain | None
    out_of_distribution: bool | None
    error: str | None = None
    score: float | None = None
    artifact: str | None = None


def _rank(o: Outcome) -> tuple[bool, float]:
    return (o.gain is None, -(o.gain.low if o.gain is not None else 0.0))


def beam_search(
    cands: Sequence[Edit],
    evaluate: Callable[[tuple[Edit, ...]], Outcome],
    *,
    width: int = 3,
    depth: int = MAX_EDITS,
) -> list[Outcome]:
    """Every evaluated variant, best lower bound first (failed ones last)."""
    depth = min(depth, MAX_EDITS)
    results = [evaluate((e,)) for e in cands]
    working = [o for o in results if o.gain is not None]
    usable = [o.edits[0] for o in working]
    seen = {frozenset(o.edits) for o in results}
    level = sorted(working, key=_rank)[:width]
    for _ in range(2, depth + 1):
        grown: list[Outcome] = []
        for base in level:
            kinds = {e.kind for e in base.edits}
            for extra in usable:
                if extra.kind in kinds:
                    continue
                combo = canonical((*base.edits, extra))
                key = frozenset(combo)
                if key in seen:
                    continue
                seen.add(key)
                outcome = evaluate(combo)
                results.append(outcome)
                if outcome.gain is not None:
                    grown.append(outcome)
        level = sorted(grown, key=_rank)[:width]
    return sorted(results, key=_rank)
