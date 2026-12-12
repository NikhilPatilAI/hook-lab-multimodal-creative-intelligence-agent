"""The MCP server exposes the registry through the same gateway, in process via ``mcp.Client``."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import pytest

from hooklab_core.agent.gateway import MemoryAudit, ToolGateway
from hooklab_core.agent.sources import MemoryReportSource, StoredReport
from hooklab_core.agent.tools import EXTERNAL_TOOLS, REGISTRY, ToolContext
from hooklab_core.report import Report
from hooklab_core.scoring import NoModelScorer
from hooklab_mcp.server import Throttle, build_server
from mcp import Client

BASE = Path(__file__).resolve().parents[2] / "evals" / "agent_scenarios" / "base_report.json"
WS = uuid.uuid4()

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _server(
    workspace: uuid.UUID | None, throttle: Throttle | None = None
) -> tuple[object, MemoryAudit, uuid.UUID]:
    source = MemoryReportSource()
    report_id = uuid.uuid4()
    report = Report.model_validate(json.loads(BASE.read_text(encoding="utf-8")))
    source.add(WS, StoredReport(report_id, uuid.uuid4(), report))
    audit = MemoryAudit()

    def make(ws: uuid.UUID) -> ToolGateway:
        return ToolGateway(
            ToolContext(workspace_id=ws, reports=source, scorer=NoModelScorer()),
            audit,
            caller="mcp",
        )

    server = build_server(make, workspace_of=lambda: workspace, throttle=throttle)
    return server, audit, report_id


async def test_lists_every_external_tool_and_hides_costly_ones() -> None:
    server, _, _ = _server(WS)
    async with Client(server) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    assert set(tools) == set(EXTERNAL_TOOLS)
    assert "generate_cover_variant" not in tools
    schema = tools["explain_score"].input_schema
    assert schema["required"] == ["report_id"]
    assert "workspace_id" not in json.dumps(schema)


async def test_call_returns_the_same_result_as_the_gateway() -> None:
    server, audit, report_id = _server(WS)
    async with Client(server) as client:
        result = await client.call_tool("explain_score", {"report_id": str(report_id)})
    assert not result.is_error
    assert result.structured_content is not None
    assert result.structured_content["score"]["status"] == "unavailable"
    ids = {ev["id"] for ev in result.structured_content["evidence"]}
    assert "ev.first_word" in ids
    assert [(e.caller, e.tool, e.status) for e in audit.entries] == [("mcp", "explain_score", "ok")]


async def test_unauthenticated_calls_are_refused() -> None:
    server, audit, report_id = _server(None)
    async with Client(server) as client:
        result = await client.call_tool("explain_score", {"report_id": str(report_id)})
    assert result.is_error
    assert audit.entries == []


async def test_another_workspace_cannot_read_the_report() -> None:
    server, _, report_id = _server(uuid.uuid4())
    async with Client(server) as client:
        result = await client.call_tool("extract_timeline", {"report_id": str(report_id)})
    assert result.is_error


async def test_later_milestone_tools_answer_unavailable() -> None:
    server, _, _ = _server(WS)
    async with Client(server) as client:
        result = await client.call_tool(
            "extract_cover_candidates", {"report_id": str(uuid.UUID(int=1))}
        )
    assert result.structured_content is not None
    assert result.structured_content["status"] == "unavailable"
    assert result.structured_content["lands_in"] == "the cover lab"


async def test_a_flooding_client_is_slowed_down_before_any_tool_runs() -> None:
    calls: list[int] = []

    def throttle() -> int | None:
        calls.append(1)
        return None if len(calls) <= 1 else 30

    server, audit, report_id = _server(WS, throttle)
    async with Client(server) as client:
        first = await client.call_tool("explain_score", {"report_id": str(report_id)})
        second = await client.call_tool("explain_score", {"report_id": str(report_id)})
    assert not first.is_error
    assert second.is_error
    assert "Too many requests" in json.dumps(second.model_dump(mode="json"))
    assert len(audit.entries) == 1


def test_registry_and_external_list_agree() -> None:
    assert set(REGISTRY) > EXTERNAL_TOOLS
    assert {n for n, s in REGISTRY.items() if s.needs_approval} == {"generate_cover_variant"}
