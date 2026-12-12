"""The proof rule for an edit.

Each ensemble member scores the original and the variant (both rendered the same way and cut to
the same length). The gain's lower bound is the smallest member gain minus a noise margin measured
with null edits (a change no viewer would notice). An edit is recommended only when that bound is
above zero and the variant is not out of distribution: every member must agree it helps, by more
than the model's own jitter.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Gain:
    mean: float
    low: float
    high: float


def gain(original: Sequence[float], variant: Sequence[float], *, margin: float) -> Gain:
    if not original or len(original) != len(variant):
        raise ValueError("the original and the variant need scores from the same members")
    diffs = [v - o for o, v in zip(original, variant, strict=True)]
    return Gain(
        mean=sum(diffs) / len(diffs),
        low=min(diffs) - margin,
        high=max(diffs) + margin,
    )


def recommendable(g: Gain | None, *, out_of_distribution: bool | None) -> bool:
    return g is not None and g.low > 0.0 and out_of_distribution is False
