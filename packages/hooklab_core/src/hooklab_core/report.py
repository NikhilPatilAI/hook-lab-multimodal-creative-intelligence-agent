"""The Hook X-Ray report (F1): the score block, the perception timeline and honest limits."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict

from hooklab_core.perception.schema import Timeline
from hooklab_core.retrieval.schema import UNAVAILABLE_NOT_RUN, Examples
from hooklab_core.scoring import Scorer, ScoreResult

# report-2 (M7) adds ``examples``; report-1 payloads still load, with examples "not looked up".
REPORT_VERSION: Final = "report-2"


class Report(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    report_version: str = REPORT_VERSION
    score: ScoreResult
    timeline: Timeline
    limitations: list[str]
    examples: Examples = UNAVAILABLE_NOT_RUN


def build_report(timeline: Timeline, scorer: Scorer, examples: Examples | None = None) -> Report:
    """Score the timeline with a trained model (or say there is none) and attach the limits."""
    score = scorer.score(timeline)
    limitations = list(timeline.warnings)
    if score.status == "unavailable":
        limitations.append(
            "No Hook Score yet: no trained model is available. The timeline and evidence below "
            "are measured from the video itself."
        )
        limitations.append(
            "Attention importance per window needs a trained scorer (it re-scores the video with "
            "each window blurred and muted), so windows show measured signals only."
        )
    return Report(
        score=score,
        timeline=timeline,
        limitations=limitations,
        examples=examples or UNAVAILABLE_NOT_RUN,
    )
