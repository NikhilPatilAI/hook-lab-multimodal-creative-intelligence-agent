"""The tool gateway: allow-lists, validation, approval, timeouts, idempotent replay and audit."""

from __future__ import annotations

import time
import uuid
from dataclasses import replace

import pytest

from hooklab_core.agent.gateway import (
    ApprovalRequired,
    ForbiddenTool,
    MemoryAudit,
    ToolGateway,
    idempotency_key,
)
from hooklab_core.agent.sources import MemoryReportSource, StoredReport
from hooklab_core.agent.tools import REGISTRY, ToolContext, ToolSpec, Unavailable
from hooklab_core.perception.schema import Timeline
from hooklab_core.report import Report
from hooklab_core.retrieval.schema import ExampleItem, Examples
from hooklab_core.scoring import NoModelScorer

WS = uuid.UUID("00000000-0000-0000-0000-000000000001")
OTHER_WS = uuid.UUID("00000000-0000-0000-0000-000000000002")


@pytest.fixture
def setup(sample_report: Report) -> tuple[ToolGateway, MemoryAudit, uuid.UUID]:
    source = MemoryReportSource()
    report = sample_report
    report_id = uuid.uuid4()
    source.add(WS, StoredReport(report_id, uuid.uuid4(), report))
    audit = MemoryAudit()
    ctx = ToolContext(workspace_id=WS, reports=source, scorer=NoModelScorer())
    return ToolGateway(ctx, audit, caller="agent"), audit, report_id


def test_allowed_tool_runs_and_is_audited(
    setup: tuple[ToolGateway, MemoryAudit, uuid.UUID],
) -> None:
    gateway, audit, report_id = setup
    record = gateway.call(
        "explain_score", {"report_id": str(report_id)}, allowed={"explain_score"}, node="diagnose"
    )
    assert record.status == "ok"
    assert record.result is not None
    assert record.result["score"]["status"] == "unavailable"
    assert [(e.tool, e.status, e.node) for e in audit.entries] == [
        ("explain_score", "ok", "diagnose")
    ]


def test_tool_outside_the_allow_list_is_refused_and_audited_but_never_run(
    setup: tuple[ToolGateway, MemoryAudit, uuid.UUID],
) -> None:
    gateway, audit, report_id = setup
    with pytest.raises(ForbiddenTool):
        gateway.call("score_hook", {"report_id": str(report_id)}, allowed={"explain_score"})
    assert [(e.tool, e.status) for e in audit.entries] == [("score_hook", "forbidden")]


def test_unknown_tool_is_forbidden(setup: tuple[ToolGateway, MemoryAudit, uuid.UUID]) -> None:
    gateway, _, _ = setup
    with pytest.raises(ForbiddenTool):
        gateway.call("delete_everything", {}, allowed={"delete_everything"})


def test_bad_arguments_give_an_error_record_not_an_exception(
    setup: tuple[ToolGateway, MemoryAudit, uuid.UUID],
) -> None:
    gateway, audit, _ = setup
    record = gateway.call("explain_score", {"report_id": "nope"}, allowed={"explain_score"})
    assert record.status == "error"
    assert "report_id" in (record.error or "")
    assert audit.entries[-1].status == "error"


def test_extra_arguments_are_rejected(setup: tuple[ToolGateway, MemoryAudit, uuid.UUID]) -> None:
    gateway, _, report_id = setup
    record = gateway.call(
        "explain_score",
        {"report_id": str(report_id), "workspace_id": str(OTHER_WS)},
        allowed={"explain_score"},
    )
    assert record.status == "error"


def test_another_workspaces_report_is_not_found(
    setup: tuple[ToolGateway, MemoryAudit, uuid.UUID],
) -> None:
    gateway, _, _ = setup
    record = gateway.call(
        "explain_score", {"report_id": str(uuid.uuid4())}, allowed={"explain_score"}
    )
    assert record.status == "error"
    assert record.error == "No such report in this workspace."


def test_costly_tool_needs_approval(setup: tuple[ToolGateway, MemoryAudit, uuid.UUID]) -> None:
    gateway, audit, report_id = setup
    args = {"report_id": str(report_id), "candidate_id": "c1"}
    with pytest.raises(ApprovalRequired):
        gateway.call("generate_cover_variant", args, allowed={"generate_cover_variant"})
    assert audit.entries == []
    record = gateway.call(
        "generate_cover_variant", args, allowed={"generate_cover_variant"}, approved=True
    )
    assert record.status == "unavailable"
    assert record.result is not None
    assert record.result["lands_in"] == "the cover lab"


def test_ok_results_replay_from_the_audit_log(
    setup: tuple[ToolGateway, MemoryAudit, uuid.UUID],
) -> None:
    gateway, audit, report_id = setup
    args = {"report_id": str(report_id)}
    first = gateway.call("extract_timeline", args, allowed={"extract_timeline"})
    second = gateway.call("extract_timeline", args, allowed={"extract_timeline"})
    assert not first.replayed
    assert second.replayed
    assert second.result == first.result
    assert len(audit.entries) == 2


def test_idempotency_key_is_per_workspace_tool_version_and_arguments() -> None:
    spec = REGISTRY["extract_timeline"]
    key = idempotency_key(WS, spec, {"report_id": "a"})
    assert key == idempotency_key(WS, spec, {"report_id": "a"})
    assert key != idempotency_key(OTHER_WS, spec, {"report_id": "a"})
    assert key != idempotency_key(WS, spec, {"report_id": "b"})
    assert key != idempotency_key(WS, replace(spec, version="2"), {"report_id": "a"})


def test_slow_tool_times_out(setup: tuple[ToolGateway, MemoryAudit, uuid.UUID]) -> None:
    gateway, audit, _ = setup

    def slow(_ctx: ToolContext, _args: object) -> Unavailable:
        time.sleep(1.0)
        return Unavailable(lands_in="never")

    spec = ToolSpec(
        "slow",
        "test",
        REGISTRY["get_creator_voice"].input_model,
        Unavailable,
        slow,
        timeout_s=0.05,
        est_cost_inr=0.0,
    )
    gateway.registry = {**gateway.registry, "slow": spec}
    record = gateway.call("slow", {}, allowed={"slow"})
    assert record.status == "timeout"
    assert audit.entries[-1].status == "timeout"


def test_later_milestone_tools_say_so(setup: tuple[ToolGateway, MemoryAudit, uuid.UUID]) -> None:
    gateway, _, report_id = setup
    record = gateway.call(
        "extract_cover_candidates",
        {"report_id": str(report_id)},
        allowed={"extract_cover_candidates"},
    )
    assert record.status == "unavailable"
    assert record.result is not None
    assert record.result["lands_in"] == "the cover lab"


def test_library_search_without_a_library_says_so(
    setup: tuple[ToolGateway, MemoryAudit, uuid.UUID],
) -> None:
    gateway, _, report_id = setup
    record = gateway.call(
        "search_hook_library", {"report_id": str(report_id)}, allowed={"search_hook_library"}
    )
    assert record.status == "unavailable"
    assert record.result is not None
    assert record.result["items"] == []
    assert "not connected" in record.result["reason"]


def test_library_search_returns_items_for_the_callers_report(
    setup: tuple[ToolGateway, MemoryAudit, uuid.UUID],
) -> None:
    gateway, _, report_id = setup
    seen: list[tuple[str, int]] = []
    item = ExampleItem(
        id=uuid.uuid4(),
        source="snapugc",
        hook_text="Ye ek galti aapki dal kharab kar rahi hai",
        label_percentile=91.0,
        match="both",
        why=["Speech starts at 0.2 s (yours: 3.0 s)."],
    )

    def library(timeline: Timeline, k: int) -> Examples:
        seen.append((timeline.video.filename, k))
        return Examples(status="ok", mode="hybrid", items=[item])

    gateway.ctx = replace(gateway.ctx, library=library)
    record = gateway.call(
        "search_hook_library",
        {"report_id": str(report_id), "k": 2},
        allowed={"search_hook_library"},
    )
    assert record.status == "ok"
    assert record.result is not None
    assert record.result["items"] == [
        {
            "id": str(item.id),
            "hook": item.hook_text,
            "percentile": 91.0,
            "match": "both",
            "why": item.why,
        }
    ]
    assert seen
    assert seen[0][1] == 2
