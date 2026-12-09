"""The Hook X-Ray report: built from a timeline, and its score only ever comes from a Scorer."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from hooklab_core.perception.schema import Timeline
from hooklab_core.report import REPORT_VERSION, Report, build_report
from hooklab_core.scoring import NoModelScorer, ScoreResult

from .timeline_factory import make_timeline


class FixedScorer:
    name = "fixed"

    def score(self, timeline: Timeline) -> ScoreResult:
        return ScoreResult(
            status="ok",
            tier="tier0",
            model_version="tier0-test",
            hold_rate_5s=62.0,
            interval_90=(51.0, 73.0),
            reason="",
        )


def test_without_a_trained_model_the_score_is_unavailable_and_says_why() -> None:
    report = build_report(make_timeline(), NoModelScorer())
    assert report.report_version == REPORT_VERSION
    assert report.score.status == "unavailable"
    assert report.score.hold_rate_5s is None
    assert report.score.interval_90 is None
    assert "trained" in report.score.reason
    assert any("score" in note.lower() for note in report.limitations)


def test_report_keeps_the_timeline_and_its_evidence() -> None:
    timeline = make_timeline(warnings=["ASR unavailable"])
    report = build_report(timeline, NoModelScorer())
    assert report.timeline == timeline
    assert [e.id for e in report.timeline.evidence] == ["ev.leading_silence"]
    assert "ASR unavailable" in report.limitations


def test_score_comes_from_the_scorer() -> None:
    report = build_report(make_timeline(), FixedScorer())
    assert report.score.hold_rate_5s == 62.0
    assert report.score.interval_90 == (51.0, 73.0)


def test_report_round_trips_through_json() -> None:
    report = build_report(make_timeline(), FixedScorer())
    assert Report.model_validate_json(report.model_dump_json()) == report


@pytest.mark.parametrize(
    "bad",
    [
        {"status": "ok", "hold_rate_5s": None, "interval_90": None},
        {"status": "ok", "hold_rate_5s": 101.0, "interval_90": (90.0, 100.0)},
        {"status": "ok", "hold_rate_5s": 50.0, "interval_90": (60.0, 70.0)},
        {"status": "unavailable", "hold_rate_5s": 50.0, "interval_90": None},
    ],
)
def test_score_result_refuses_inconsistent_values(bad: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        ScoreResult(tier=None, model_version=None, reason="x", **bad)  # type: ignore[arg-type]
