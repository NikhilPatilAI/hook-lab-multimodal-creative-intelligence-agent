"""The scoring client: the only place a Hook Score can come from.

Scores are produced by trained, evaluated models (core rule: measurement is separated from
generation). Until M3 trains Tier 0 and Tier 1, ``NoModelScorer`` reports the score as
unavailable and says why; the product never shows a number no model produced.
"""

from __future__ import annotations

from typing import Literal, Protocol, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from hooklab_core.perception.schema import Timeline

Percent = float


class ScoreResult(BaseModel):
    """Predicted share of viewers still watching at 5 s, on a 0 to 100 scale."""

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
    "No trained model yet. Hook Lab only shows scores from models trained and evaluated on real "
    "retention labels, and the training data (SnapUGC) is waiting on a licence check."
)


class NoModelScorer:
    """TODO(blocked): M3 trains Tier 0 and Tier 1 once the SnapUGC terms are verified."""

    name = "none"

    def score(self, timeline: Timeline) -> ScoreResult:
        return ScoreResult(
            status="unavailable", tier=None, model_version=None, reason=NO_MODEL_REASON
        )
