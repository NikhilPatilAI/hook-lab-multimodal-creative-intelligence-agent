"""The scoring client: the only place a Hook Score can come from.

Scores are produced by trained, evaluated models (core rule: measurement is separated from
generation). :func:`load_scorer` picks the best trained model on disk (Tier 1 stacked on Tier 0,
else Tier 0); without
one, ``NoModelScorer`` reports the score as unavailable and says why. The product never shows a
number no model produced.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Literal, Protocol, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from hooklab_core.perception.schema import Timeline

if TYPE_CHECKING:
    from hooklab_core.config import Settings

log = logging.getLogger(__name__)

Percent = float


class ScoreResult(BaseModel):
    """A model's score on a 0 to 100 scale with its 90% interval.

    ``hold_rate_5s`` is a predicted share of viewers still watching at 5 s (a model trained on raw
    retention). ``percentile`` is a predicted rank among the training videos; SnapUGC models fill
    only this, because their label is rank-normalised (ADR 0010).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: Literal["ok", "unavailable"]
    tier: str | None
    model_version: str | None
    hold_rate_5s: float | None = Field(default=None, ge=0.0, le=100.0)
    interval_90: tuple[float, float] | None = None
    percentile: float | None = Field(default=None, ge=0.0, le=100.0)
    out_of_distribution: bool | None = None
    reason: str

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.status == "unavailable":
            if self.hold_rate_5s is not None or self.interval_90 is not None:
                raise ValueError("an unavailable score carries no numbers")
            return self
        # A hold-rate model fills hold_rate_5s; a model trained on a rank label (SnapUGC,
        # ADR 0010) fills only percentile. The interval belongs to whichever is the value.
        value = self.hold_rate_5s if self.hold_rate_5s is not None else self.percentile
        if value is None or self.interval_90 is None:
            raise ValueError("a score needs its value and its 90% interval")
        low, high = self.interval_90
        if not 0.0 <= low <= value <= high <= 100.0:
            raise ValueError("the interval must contain the score and stay within 0 to 100")
        return self


class Scorer(Protocol):
    name: str

    def score(self, timeline: Timeline) -> ScoreResult: ...


NO_MODEL_REASON = (
    "No trained score model is installed on this server. Hook Lab only shows scores from models "
    "trained and evaluated on real outcome labels, so there is no number (run make eval to train "
    "Tier 0)."
)


class NoModelScorer:
    """The fallback when no trained model can be loaded: says so instead of guessing."""

    name = "none"

    def score(self, timeline: Timeline) -> ScoreResult:
        return ScoreResult(
            status="unavailable", tier=None, model_version=None, reason=NO_MODEL_REASON
        )


def load_scorer(settings: Settings) -> Scorer:
    """The best trained scorer available, or :class:`NoModelScorer`. A missing or broken model
    degrades the score to unavailable; it never stops the API, worker or MCP server."""
    try:
        from hooklab_core.modeling.tier0 import load_tier0  # needs the ``model`` extra

        tier0 = load_tier0(settings.tier0_model_dir)
    except Exception as exc:  # missing extra, unreadable or mismatched model files
        log.warning(
            "Tier 0 model not loaded (%s: %s); scores are unavailable", type(exc).__name__, exc
        )
        return NoModelScorer()
    if tier0 is None:
        log.info("no Tier 0 model under %s; scores are unavailable", settings.tier0_model_dir)
        return NoModelScorer()
    try:
        from hooklab_core.modeling.tier1 import load_tier1

        tier1 = load_tier1(settings.tier1_model_dir, settings.tier0_model_dir)
    except Exception as exc:  # unreadable, mismatched or stacked on another Tier 0
        log.warning("Tier 1 model not loaded (%s: %s); using Tier 0", type(exc).__name__, exc)
        tier1 = None
    if tier1 is not None:
        log.info("scoring with %s stacked on %s", tier1.version, tier0.version)
        return tier1
    log.info("scoring with %s", tier0.version)
    return tier0
