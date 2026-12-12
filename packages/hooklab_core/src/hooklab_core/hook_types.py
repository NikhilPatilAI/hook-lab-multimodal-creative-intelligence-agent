"""Hook type tags (research idea, M7): what kind of opening a hook is, from its words.

Six types, each a fixed word rule in English, Roman Hinglish and Devanagari: a question, a number
or list, talking to the viewer, a command, a first-person story, a curiosity word. A hook can be
several types or none. ``ml/eval/hook_types.py`` measures each type on the labelled hook library:
the mean Hook Rank of hooks of that type with a 95% bootstrap interval, and the difference from
hooks that are not, only where both groups have at least ``MIN_EXAMPLES`` hooks. The SnapUGC label
is a rank among Spotlight videos (ADR 0010), so these are rank points, never a share of viewers,
and the link is observed, not causal. Nothing here is estimated by an LLM.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from importlib.resources import files
from typing import Any, Final

import numpy as np

ASSET: Final = "hook_types.json"
MIN_EXAMPLES: Final = 30

_LETTER = r"[\wऀ-ॿ]"


def _words(*words: str) -> re.Pattern[str]:
    """Whole words only, in Latin or Devanagari script (``\\b`` is unreliable on Devanagari)."""
    alternatives = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
    return re.compile(rf"(?<!{_LETTER})(?:{alternatives})(?!{_LETTER})", re.IGNORECASE)


def _first_word(text: str) -> str:
    match = re.search(rf"{_LETTER}[\wऀ-ॿ']*", text)
    return match.group(0).lower() if match else ""


_QUESTION_START = frozenset(
    [
        "what",
        "why",
        "how",
        "who",
        "when",
        "where",
        "which",
        "do",
        "does",
        "did",
        "can",
        "could",
        "would",
        "should",
        "is",
        "are",
    ]
)
_QUESTION_ANYWHERE = _words(
    "kya", "kaise", "kyun", "kyon", "kab", "kaun", "kahan", "kitna", "kitne",
    "क्या", "कैसे", "क्यों", "कब", "कौन", "कहाँ", "कहां", "कितना", "कितने",
)  # fmt: skip
_COUNT = _words(
    "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "twenty", "hundred",
    "top",
)  # fmt: skip
_DIGIT = re.compile(r"[0-9\u0966-\u096f]")  # ASCII and Devanagari digits
_YOU = _words(
    "you", "your", "you're", "youre", "yours", "yourself", "aap", "aapka", "aapki", "aapke",
    "aapko", "tum", "tumhara", "tumhari", "tumhe", "tumko", "आप", "आपका", "आपकी", "आपको", "तुम",
    "तुम्हारा", "तुम्हें",
)  # fmt: skip
_COMMAND_START = frozenset(
    [
        "stop",
        "wait",
        "watch",
        "look",
        "listen",
        "don't",
        "dont",
        "never",
        "try",
        "imagine",
        "ruko",
        "dekho",
        "suno",
        "रुको",
        "देखो",
        "सुनो",
    ]
)
_STORY = _words(
    "i", "i'm", "im", "i've", "ive", "my", "me", "we", "our", "maine", "mera", "meri", "mere",
    "humne", "मैं", "मैंने", "मेरा", "मेरी", "मेरे", "हमने",
)  # fmt: skip
_CURIOSITY = _words(
    "secret", "secrets", "nobody", "no one", "truth", "hack", "hacks", "trick", "tricks",
    "mistake", "mistakes", "wrong", "myth", "hidden", "raaz", "sach", "galti", "राज़", "राज",
    "सच", "गलती", "ग़लती",
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class HookType:
    id: str
    label: str
    check: Callable[[str], bool]


TYPES: Final[tuple[HookType, ...]] = (
    HookType(
        "question",
        "Opens with a question",
        lambda t: (
            "?" in t or _first_word(t) in _QUESTION_START or bool(_QUESTION_ANYWHERE.search(t))
        ),
    ),
    HookType(
        "number",
        "Promises a number or a list",
        lambda t: bool(_DIGIT.search(t) or _COUNT.search(t)),
    ),
    HookType("you", "Talks to the viewer", lambda t: bool(_YOU.search(t))),
    HookType("command", "Starts with a command", lambda t: _first_word(t) in _COMMAND_START),
    HookType("story", "Starts a first-person story", lambda t: bool(_STORY.search(t))),
    HookType("curiosity", "Uses a curiosity word", lambda t: bool(_CURIOSITY.search(t))),
)
_BY_ID: Final = {t.id: t for t in TYPES}


def classify(text: str) -> frozenset[str]:
    """The type ids of one hook's text (speech and on-screen text of its first seconds)."""
    return frozenset(t.id for t in TYPES if t.check(text))


@dataclass(frozen=True, slots=True)
class Measured:
    """One type on the library, on the label's 0 to 1 rank scale. Means and the difference are
    None when either group has fewer than ``MIN_EXAMPLES`` hooks."""

    type: str
    n_with: int
    n_without: int
    mean_with: float | None
    mean_ci_low: float | None
    mean_ci_high: float | None
    diff: float | None
    ci_low: float | None
    ci_high: float | None
    shown: bool


@dataclass(frozen=True, slots=True)
class Item:
    """One of a report's own hook types, with how that type ranks in the library."""

    type: str
    label: str
    n_with: int
    mean_with: float | None
    mean_ci_low: float | None
    mean_ci_high: float | None
    diff: float | None
    ci_low: float | None
    ci_high: float | None
    shown: bool


def measure(
    texts: Sequence[str], labels: Sequence[float], *, n_boot: int = 2000, seed: int = 0
) -> list[Measured]:
    """Bootstrap each type's mean label and its difference from the other hooks. Each group is
    resampled on its own. ``shown`` is True when the difference's interval excludes zero."""
    if len(texts) != len(labels):
        raise ValueError("texts and labels differ in length")
    y = np.asarray(labels, dtype=float)
    kinds = [classify(t) for t in texts]
    rng = np.random.default_rng(seed)
    out: list[Measured] = []
    for hook_type in TYPES:
        mask = np.asarray([hook_type.id in k for k in kinds], dtype=bool)
        with_, without = y[mask], y[~mask]
        if len(with_) < MIN_EXAMPLES or len(without) < MIN_EXAMPLES:
            out.append(
                Measured(
                    hook_type.id,
                    len(with_),
                    len(without),
                    None,
                    None,
                    None,
                    None,
                    None,
                    None,
                    shown=False,
                )
            )
            continue
        a = rng.choice(with_, size=(n_boot, len(with_)), replace=True).mean(axis=1)
        b = rng.choice(without, size=(n_boot, len(without)), replace=True).mean(axis=1)
        m_low, m_high = (float(q) for q in np.percentile(a, [2.5, 97.5]))
        low, high = (float(q) for q in np.percentile(a - b, [2.5, 97.5]))
        out.append(
            Measured(
                hook_type.id,
                len(with_),
                len(without),
                float(with_.mean()),
                m_low,
                m_high,
                float(with_.mean() - without.mean()),
                low,
                high,
                shown=low > 0 or high < 0,
            )
        )
    return out


def for_text(text: str, measured: Sequence[Measured]) -> list[Item]:
    """The hook's own types, in the order measured, each with its library measurement."""
    kinds = classify(text)
    return [
        Item(
            type=m.type,
            label=_BY_ID[m.type].label,
            n_with=m.n_with,
            mean_with=m.mean_with,
            mean_ci_low=m.mean_ci_low,
            mean_ci_high=m.mean_ci_high,
            diff=m.diff,
            ci_low=m.ci_low,
            ci_high=m.ci_high,
            shown=m.shown,
        )
        for m in measured
        if m.type in kinds and m.type in _BY_ID
    ]


def to_json(measured: Sequence[Measured]) -> list[dict[str, Any]]:
    return [asdict(m) for m in measured]


def load() -> list[Measured] | None:
    """The packaged measurement, or None before ``make eval-hook-types`` has run."""
    asset = files("hooklab_core") / "assets" / ASSET
    if not asset.is_file():
        return None
    body = json.loads(asset.read_text(encoding="utf-8"))
    return [Measured(**row) for row in body["types"]]
