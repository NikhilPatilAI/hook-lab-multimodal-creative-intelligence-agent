"""Score hooks from text alone with the served Tier 1 model, and rank rewrites against one.

The score is the text branch of the trained fusion model (frames and audio masked), with the
90% interval measured for exactly this input. A rewrite "beats the original" only when every
ensemble member gives it more than the null-edit margin: the most the members move when a hook
changes only in case or punctuation. The feature reasons beside a score are descriptions of the
training data, quoted from the eval; they never produce or change a number.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final, Literal, Protocol

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, Field

from hooklab_core.perception.romanize import has_devanagari
from hooklab_core.retrieval.embed import EmbedderUnavailable, TextEmbedder
from hooklab_core.script.calibration import Calibration
from hooklab_core.script.features import FEATURES, features, hindi_share, scoring_text

MAX_CANDIDATES: Final = 8
HINDI_WARNING_SHARE: Final = 0.3

UNCALIBRATED: Final = (
    "Script Doctor's interval has not been measured for the installed score model, so it shows "
    "no number (run make eval-text)."
)
NO_MODEL: Final = (
    "No trained score model with a text branch is installed, so there is no number (install "
    "the Tier 1 weights with make weights)."
)

NO_EMBEDDER: Final = (
    "The E5 text model that turns a hook into the score model's input is not available on this "
    "server, so there is no number (allow model downloads once, or run make models)."
)


class TextModel(Protocol):
    version: str

    def text_member_scores(self, text: NDArray[np.float32]) -> NDArray[np.float32]: ...


class TextScore(BaseModel):
    model_config = ConfigDict(frozen=True)

    text: str
    status: Literal["ok", "unavailable"]
    percentile: float | None = None
    interval_90: tuple[float, float] | None = None
    model_version: str | None = None
    language_warning: str | None = None
    reason: str | None = None


class Reason(BaseModel):
    model_config = ConfigDict(frozen=True)

    feature: str
    change: Literal["adds", "drops"]
    clear_link: bool
    text: str


class Ranked(BaseModel):
    model_config = ConfigDict(frozen=True)

    text: str
    score: TextScore
    gain: float | None = None
    gain_low: float | None = None
    member_gains: list[float] = Field(default_factory=list)
    beats_original: bool = False
    reasons: list[Reason] = Field(default_factory=list)


def language_warning(text: str, calibration: Calibration) -> str | None:
    """Said whenever the text is mostly Hindi: the score model barely saw Hindi hooks."""
    if not (has_devanagari(text) or hindi_share(text) >= HINDI_WARNING_SHARE):
        return None
    return (
        f"Hook Lab's score model learned from {calibration.train_hooks} spoken hooks: "
        f"{calibration.train_roman_hinglish} Roman Hinglish and {calibration.train_devanagari} "
        "in Devanagari. For a Hindi or Hinglish hook the score is unmeasured: treat it as rough."
    )


def _reason(name: str, change: Literal["adds", "drops"], calibration: Calibration) -> Reason:
    link = calibration.features.get(name)
    label = FEATURES[name]
    verb = "Adds" if change == "adds" else "Drops"
    if link is None or link.diff is None or link.diff_ci_low is None or link.diff_ci_high is None:
        return Reason(feature=name, change=change, clear_link=False, text=f"{verb}: {label}.")
    measured = (
        f"train hooks with it differed by {link.diff:+.1f} "
        f"[{link.diff_ci_low:+.1f}, {link.diff_ci_high:+.1f}] on the label"
    )
    note = "a clear link" if link.clear else "no clear link"
    return Reason(
        feature=name,
        change=change,
        clear_link=link.clear,
        text=f"{verb}: {label} ({measured}, {note}; a description, not a cause).",
    )


def reasons(original: str, rewrite: str, calibration: Calibration) -> list[Reason]:
    before, after = features(original), features(rewrite)
    out = []
    for name in FEATURES:
        if after[name] and not before[name]:
            out.append(_reason(name, "adds", calibration))
        elif before[name] and not after[name]:
            out.append(_reason(name, "drops", calibration))
    return out


class TextScorer:
    def __init__(
        self,
        model: TextModel | None,
        embedder: TextEmbedder | None,
        calibration: Calibration | None,
    ) -> None:
        self.model = model
        self.embedder = embedder
        self.calibration = calibration

    @property
    def available(self) -> bool:
        return self.model is not None and self.embedder is not None and self.calibration is not None

    def _members(self, texts: Sequence[str]) -> NDArray[np.float64]:
        assert self.model is not None  # noqa: S101 (checked by callers)
        assert self.embedder is not None  # noqa: S101
        vectors = np.asarray(
            self.embedder.embed_passages([scoring_text(t) for t in texts]), dtype=np.float32
        )
        return self.model.text_member_scores(vectors).astype(np.float64)

    def _unavailable(self, text: str) -> TextScore:
        reason = NO_MODEL if self.model is None or self.embedder is None else UNCALIBRATED
        return TextScore(text=text, status="unavailable", reason=reason)

    def _score(self, text: str, members: NDArray[np.float64]) -> TextScore:
        assert self.calibration is not None  # noqa: S101
        assert self.model is not None  # noqa: S101
        value = float(np.clip(members.mean(), 0.0, 100.0))
        half = self.calibration.halfwidth
        return TextScore(
            text=text,
            status="ok",
            percentile=round(value, 1),
            interval_90=(round(max(0.0, value - half), 1), round(min(100.0, value + half), 1)),
            model_version=self.model.version,
            language_warning=language_warning(text, self.calibration),
        )

    def score(self, texts: Sequence[str]) -> list[TextScore]:
        if not self.available:
            return [self._unavailable(t) for t in texts]
        try:
            members = self._members(texts)
        except EmbedderUnavailable:
            return [TextScore(text=t, status="unavailable", reason=NO_EMBEDDER) for t in texts]
        return [self._score(t, members[:, i]) for i, t in enumerate(texts)]

    def rank(self, original: str, candidates: Sequence[str]) -> list[Ranked]:
        """Candidates scored against the original, best first; unranked if unavailable."""
        if len(candidates) > MAX_CANDIDATES:
            raise ValueError(f"at most {MAX_CANDIDATES} candidates can be ranked")
        if not self.available:
            return [Ranked(text=c, score=self._unavailable(c)) for c in candidates]
        assert self.calibration is not None  # noqa: S101
        try:
            members = self._members([original, *candidates])
        except EmbedderUnavailable:
            return [
                Ranked(text=c, score=TextScore(text=c, status="unavailable", reason=NO_EMBEDDER))
                for c in candidates
            ]
        out = []
        for i, text in enumerate(candidates, start=1):
            gains = members[:, i] - members[:, 0]
            out.append(
                Ranked(
                    text=text,
                    score=self._score(text, members[:, i]),
                    gain=round(float(gains.mean()), 2),
                    gain_low=round(float(gains.min()) - self.calibration.margin, 2),
                    member_gains=[round(float(g), 2) for g in gains],
                    beats_original=bool(gains.min() - self.calibration.margin > 0),
                    reasons=reasons(original, text, self.calibration),
                )
            )
        return sorted(out, key=lambda r: -(r.gain or 0.0))
