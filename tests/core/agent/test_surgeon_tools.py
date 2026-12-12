"""The agent's Hook Surgeon tools: proposals come from the timeline, and rendered variants and
their scores come only from a finished Hook Surgeon run (the worker renders; the agent never
does). Without a run they say so instead of guessing."""

from __future__ import annotations

import uuid
from typing import Any

import pytest

from hooklab_core.agent.gateway import MemoryAudit, ToolGateway
from hooklab_core.agent.sources import MemoryReportSource, StoredReport
from hooklab_core.agent.tools import ToolContext
from hooklab_core.report import Report
from hooklab_core.scoring import NoModelScorer

WS = uuid.UUID("00000000-0000-0000-0000-000000000001")
OTHER_WS = uuid.UUID("00000000-0000-0000-0000-000000000002")
SURGEON = frozenset({"propose_edits", "render_variant", "rescore_variant"})


def _variant(vid: str, kinds: list[str], *, low: float, proven: bool) -> dict[str, Any]:
    return {
        "id": vid,
        "edits": [{"kind": k, "start_s": 0, "length_s": 0, "factor": 1, "text": ""} for k in kinds],
        "labels": kinds,
        "descriptions": [],
        "score": 60.0,
        "gain": {"mean": low + 4.0, "low": low, "high": low + 8.0},
        "out_of_distribution": False,
        "proven": proven,
        "error": None,
        "file": f"{vid}.mp4",
    }


RESULT: dict[str, Any] = {
    "status": "ok",
    "noise_margin": 3.8,
    "recommended": "var2",
    "variants": [
        _variant("var1", ["punch_in"], low=-3.8, proven=False),
        _variant("var2", ["cold_open"], low=7.3, proven=True),
    ],
}


def _gateway(sample_report: Report, runs: dict[tuple[uuid.UUID, uuid.UUID], dict[str, Any]]):
    source = MemoryReportSource()
    report_id = uuid.uuid4()
    source.add(WS, StoredReport(report_id, uuid.uuid4(), sample_report))

    def lookup(workspace_id: uuid.UUID, rid: uuid.UUID) -> dict[str, Any] | None:
        return runs.get((workspace_id, rid))

    ctx = ToolContext(workspace_id=WS, reports=source, scorer=NoModelScorer(), surgeon=lookup)
    return ToolGateway(ctx, MemoryAudit(), caller="agent"), report_id


def test_proposals_come_from_the_timeline(sample_report: Report) -> None:
    gateway, report_id = _gateway(sample_report, {})
    record = gateway.call("propose_edits", {"report_id": str(report_id)}, allowed=SURGEON)
    assert record.status == "ok"
    assert record.result is not None
    kinds = [e["kind"] for e in record.result["edits"]]
    assert "punch_in" in kinds  # always a candidate
    assert all(e["label"] and e["description"] for e in record.result["edits"])


def test_without_a_finished_run_rendering_says_so(sample_report: Report) -> None:
    gateway, report_id = _gateway(sample_report, {})
    record = gateway.call(
        "render_variant", {"report_id": str(report_id), "edits": ["cold_open"]}, allowed=SURGEON
    )
    assert record.status == "unavailable"
    assert record.result is not None
    assert "has not run" in record.result["reason"]


def test_a_stored_variant_is_found_and_rescored(sample_report: Report) -> None:
    runs: dict[tuple[uuid.UUID, uuid.UUID], dict[str, Any]] = {}
    gateway, report_id = _gateway(sample_report, runs)
    runs[(WS, report_id)] = RESULT
    found = gateway.call(
        "render_variant", {"report_id": str(report_id), "edits": ["cold_open"]}, allowed=SURGEON
    )
    assert found.status == "ok"
    assert found.result is not None
    assert found.result["variant_id"] == "var2"
    scored = gateway.call(
        "rescore_variant", {"report_id": str(report_id), "variant_id": "var2"}, allowed=SURGEON
    )
    assert scored.status == "ok"
    assert scored.result is not None
    assert scored.result["proven"] is True
    assert scored.result["gain_low"] == pytest.approx(7.3)
    assert scored.result["noise_margin"] == pytest.approx(3.8)
    missing = gateway.call(
        "render_variant", {"report_id": str(report_id), "edits": ["word_captions"]}, allowed=SURGEON
    )
    assert missing.status == "unavailable"


def test_another_workspace_run_is_never_read(sample_report: Report) -> None:
    runs: dict[tuple[uuid.UUID, uuid.UUID], dict[str, Any]] = {}
    gateway, report_id = _gateway(sample_report, runs)
    runs[(OTHER_WS, report_id)] = RESULT
    record = gateway.call(
        "rescore_variant", {"report_id": str(report_id), "variant_id": "var2"}, allowed=SURGEON
    )
    assert record.status == "unavailable"


def test_unknown_edit_kinds_are_rejected(sample_report: Report) -> None:
    gateway, report_id = _gateway(sample_report, {})
    record = gateway.call(
        "render_variant", {"report_id": str(report_id), "edits": ["rm -rf"]}, allowed=SURGEON
    )
    assert record.status == "error"


def test_lookups_are_never_replayed_from_an_older_answer(sample_report: Report) -> None:
    """A surgeon run can finish or be re-run after the first call: the answer must be fresh."""
    runs: dict[tuple[uuid.UUID, uuid.UUID], dict[str, Any]] = {}
    gateway, report_id = _gateway(sample_report, runs)
    args = {"report_id": str(report_id), "edits": ["cold_open"]}
    assert gateway.call("render_variant", args, allowed=SURGEON).status == "unavailable"
    runs[(WS, report_id)] = RESULT
    again = gateway.call("render_variant", args, allowed=SURGEON)
    assert again.status == "ok"
    assert again.replayed is False
