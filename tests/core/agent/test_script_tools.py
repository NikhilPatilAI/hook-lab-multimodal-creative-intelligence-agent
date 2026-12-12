"""The agent's and MCP's Script Doctor tools: they score and rank with the trained text scorer and
never call the server's language model (the client writes its own candidates)."""

from __future__ import annotations

import uuid

from tests.core.script.conftest import FakeModel, HashEmbedder, calibration

from hooklab_core.agent.gateway import MemoryAudit, ToolGateway
from hooklab_core.agent.sources import MemoryReportSource, StoredReport
from hooklab_core.agent.tools import ToolContext
from hooklab_core.report import Report
from hooklab_core.scoring import NoModelScorer
from hooklab_core.script.doctor import ScriptDoctor
from hooklab_core.script.scorer import TextScorer
from hooklab_core.script.service import ScriptService

WS = uuid.UUID("00000000-0000-0000-0000-000000000001")
TOOLS = frozenset({"analyze_script", "rewrite_hook", "get_creator_voice"})


def _gateway(sample_report: Report | None = None, *, wired: bool = True):
    source = MemoryReportSource()
    report_id = uuid.uuid4()
    if sample_report is not None:
        source.add(WS, StoredReport(report_id, uuid.uuid4(), sample_report))
    embedder = HashEmbedder()
    service = ScriptService(
        None, ScriptDoctor(TextScorer(FakeModel(embedder), embedder, calibration()), None), embedder
    )
    ctx = ToolContext(
        workspace_id=WS, reports=source, scorer=NoModelScorer(), script=service if wired else None
    )
    return ToolGateway(ctx, MemoryAudit(), caller="mcp"), report_id


def test_analyze_script_scores_the_hook_with_the_measured_interval() -> None:
    gateway, _ = _gateway()
    record = gateway.call(
        "analyze_script",
        {"script": "Kya aap bhi ye galti karte ho? Aaj batata hoon."},
        allowed=TOOLS,
    )
    assert record.status == "ok"
    assert record.result is not None
    out = record.result
    assert out["score"]["status"] == "ok"
    assert out["score"]["language_warning"]  # Hinglish: said honestly
    assert "Asks a question in the first 6 words" in out["features"]
    assert "text alone" in out["note"]


def test_rewrite_hook_ranks_the_callers_candidates() -> None:
    gateway, _ = _gateway()
    record = gateway.call(
        "rewrite_hook",
        {"hook": "The ocean is wide", "candidates": ["Why do you stop?", "The ocean is big"]},
        allowed=TOOLS,
    )
    assert record.status == "ok"
    assert record.result is not None
    assert record.result["source"] == "caller"
    ranked = record.result["rewrites"]
    assert [r["text"] for r in ranked] == ["Why do you stop?", "The ocean is big"]
    assert ranked[0]["beats_original"] is True
    assert record.result["margin"] == 2.0


def test_rewrite_hook_without_candidates_ranks_templates_from_a_reports_speech(
    sample_report: Report,
) -> None:
    gateway, report_id = _gateway(sample_report)
    record = gateway.call("rewrite_hook", {"report_id": str(report_id)}, allowed=TOOLS)
    if sample_report.timeline.transcript is None:
        assert record.status == "error"
        return
    assert record.status == "ok"
    assert record.result is not None
    assert record.result["source"] == "template"
    assert len(record.result["rewrites"]) == 5


def test_rewrite_hook_needs_exactly_one_hook() -> None:
    gateway, report_id = _gateway()
    both = gateway.call("rewrite_hook", {"hook": "x y", "report_id": str(report_id)}, allowed=TOOLS)
    neither = gateway.call("rewrite_hook", {}, allowed=TOOLS)
    assert both.status == "error"
    assert neither.status == "error"


def test_without_script_doctor_the_tools_fail_cleanly() -> None:
    gateway, _ = _gateway(wired=False)
    record = gateway.call("analyze_script", {"script": "Hello there"}, allowed=TOOLS)
    assert record.status == "error"
    assert "not configured" in (record.error or "")
