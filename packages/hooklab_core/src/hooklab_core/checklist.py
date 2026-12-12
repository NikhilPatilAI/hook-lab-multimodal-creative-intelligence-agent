"""The measured brand checklist (research idea S9).

Six common hook rules, each checked against the labelled hook library: the mean label of videos
that follow the rule minus the mean of those that do not, with a 95% bootstrap interval. The
SnapUGC label is a rank among Spotlight videos (ADR 0010), so the difference is in rank points
(0 to 100), never a share of viewers.
A rule is shown on a report only when that interval excludes zero; the rest are listed as having
no clear link in our data. The link is observed, not causal: a rule can travel with something
else that matters.

``ml/eval/checklist.py`` measures and writes ``evals/results/checklist.json`` and the packaged
asset this module reads. Nothing here is estimated by an LLM.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from importlib.resources import files
from typing import Any, Final

import numpy as np

FIRST_SECOND_S: Final = 1.0
SILENCE_S: Final = 0.5
EARLY_CUT_S: Final = 2.0
ASSET: Final = "checklist.json"

Features = Mapping[str, Any]


def _early(value: Any, limit: float) -> bool:
    return value is not None and float(value) <= limit


@dataclass(frozen=True, slots=True)
class Rule:
    id: str
    label: str
    check: Callable[[Features], bool | None]


RULES: Final[tuple[Rule, ...]] = (
    Rule(
        "face_first_second",
        "Face on screen in the first second",
        lambda f: None if f.get("face_in_first_s") is None else bool(f["face_in_first_s"]),
    ),
    Rule(
        "speech_first_second",
        "Speech starts within the first second",
        lambda f: _early(f.get("speech_onset_s"), FIRST_SECOND_S),
    ),
    Rule(
        "text_first_second",
        "Text on screen within the first second",
        lambda f: _early(f.get("text_on_screen_s"), FIRST_SECOND_S),
    ),
    Rule(
        "no_leading_silence",
        "No more than 0.5 s of silence at the start",
        lambda f: float(f.get("leading_silence_s", 0.0)) <= SILENCE_S,
    ),
    Rule(
        "cut_in_hook",
        "At least one cut in the first 5 seconds",
        lambda f: int(f.get("cuts_in_hook", 0)) >= 1,
    ),
    Rule(
        "first_cut_by_2s",
        "First cut by 2 seconds",
        lambda f: _early(f.get("first_cut_s"), EARLY_CUT_S),
    ),
)
_BY_ID: Final = {rule.id: rule for rule in RULES}


@dataclass(frozen=True, slots=True)
class Measured:
    """One rule on the library. ``diff`` and the interval are on the label's 0 to 1 rank scale."""

    rule: str
    n_with: int
    n_without: int
    diff: float | None
    ci_low: float | None
    ci_high: float | None
    shown: bool


@dataclass(frozen=True, slots=True)
class Item:
    """One rule on one report. ``passes`` is None when the signal could not be measured."""

    rule: str
    label: str
    passes: bool | None
    shown: bool
    diff: float | None
    ci_low: float | None
    ci_high: float | None


def evaluate(features: Features) -> dict[str, bool | None]:
    return {rule.id: rule.check(features) for rule in RULES}


MIN_GROUP: Final = 20


def measure(
    rows: Sequence[Features],
    labels: Sequence[float],
    *,
    n_boot: int = 2000,
    seed: int = 0,
) -> list[Measured]:
    """Bootstrap the difference in mean label (rule followed minus not) for every rule. Each group
    is resampled on its own. A group smaller than ``MIN_GROUP`` gives no interval."""
    if len(rows) != len(labels):
        raise ValueError("rows and labels differ in length")
    y = np.asarray(labels, dtype=float)
    rng = np.random.default_rng(seed)
    out: list[Measured] = []
    for rule in RULES:
        verdicts = [rule.check(row) for row in rows]
        with_ = y[[v is True for v in verdicts]]
        without = y[[v is False for v in verdicts]]
        if len(with_) < MIN_GROUP or len(without) < MIN_GROUP:
            out.append(Measured(rule.id, len(with_), len(without), None, None, None, False))
            continue
        diff = float(with_.mean() - without.mean())
        a = rng.choice(with_, size=(n_boot, len(with_)), replace=True).mean(axis=1)
        b = rng.choice(without, size=(n_boot, len(without)), replace=True).mean(axis=1)
        low, high = (float(q) for q in np.percentile(a - b, [2.5, 97.5]))
        shown = low > 0 or high < 0
        out.append(Measured(rule.id, len(with_), len(without), diff, low, high, shown))
    return out


def for_features(features: Features, measured: Sequence[Measured]) -> list[Item]:
    verdicts = evaluate(features)
    return [
        Item(
            rule=m.rule,
            label=_BY_ID[m.rule].label,
            passes=verdicts[m.rule],
            shown=m.shown,
            diff=m.diff,
            ci_low=m.ci_low,
            ci_high=m.ci_high,
        )
        for m in measured
        if m.rule in _BY_ID
    ]


def to_json(measured: Sequence[Measured]) -> list[dict[str, Any]]:
    return [asdict(m) for m in measured]


def load() -> list[Measured] | None:
    """The packaged measurement, or None before ``make checklist`` has run."""
    asset = files("hooklab_core") / "assets" / ASSET
    if not asset.is_file():
        return None
    body = json.loads(asset.read_text(encoding="utf-8"))
    return [Measured(**row) for row in body["rules"]]
