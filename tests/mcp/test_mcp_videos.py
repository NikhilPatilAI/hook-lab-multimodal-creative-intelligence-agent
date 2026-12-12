"""An MCP client lists its videos and calls analyze_video against Postgres: it starts an
analysis (one on the quota), reports progress, returns the score once ready, and is refused
when the plan has none left."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import pytest
from sqlalchemy import Engine, update

from hooklab_core.agent.gateway import MemoryAudit, ToolGateway
from hooklab_core.agent.sources import PgReportSource
from hooklab_core.agent.tools import ToolContext
from hooklab_core.agent.videos import PgVideoService
from hooklab_core.db import repo
from hooklab_core.db.tables import jobs, workspaces
from hooklab_core.queue import Queue
from hooklab_core.report import Report
from hooklab_core.scoring import NoModelScorer
from hooklab_core.storage import LocalStorage
from hooklab_mcp.server import build_server
from mcp import Client

BASE = Path(__file__).resolve().parents[2] / "evals" / "agent_scenarios" / "base_report.json"

pytestmark = [pytest.mark.anyio, pytest.mark.integration]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _workspace(engine: Engine) -> uuid.UUID:
    with engine.begin() as conn:
        from sqlalchemy import insert

        return conn.execute(insert(workspaces).values(name="mcp").returning(workspaces.c.id)).one()[
            0
        ]


def _video(engine: Engine, ws: uuid.UUID, name: str) -> uuid.UUID:
    video_id, _ = repo.upsert_video(
        engine,
        ws,
        sha256=uuid.uuid4().hex * 2,
        filename=name,
        size_bytes=10,
        duration_s=8.0,
        storage_key=f"videos/{uuid.uuid4().hex}.mp4",
    )
    return video_id


def _server(engine: Engine, tmp_path: Path, ws: uuid.UUID) -> object:
    source = PgReportSource(engine, LocalStorage(tmp_path))
    videos = PgVideoService(engine, Queue(engine))
    audit = MemoryAudit()

    def make(workspace: uuid.UUID) -> ToolGateway:
        ctx = ToolContext(
            workspace_id=workspace, reports=source, scorer=NoModelScorer(), videos=videos
        )
        return ToolGateway(ctx, audit, caller="mcp")

    return build_server(make, workspace_of=lambda: ws)


def _finish(engine: Engine, ws: uuid.UUID, video_id: uuid.UUID, job_id: uuid.UUID) -> uuid.UUID:
    """Stand in for the worker: save a report and mark the job done."""
    report = Report.model_validate(json.loads(BASE.read_text(encoding="utf-8")))
    with engine.begin() as conn:
        rid = repo.insert_report(
            conn, workspace_id=ws, video_id=video_id, job_id=job_id, report=report
        )
        conn.execute(
            update(jobs).where(jobs.c.id == job_id).values(status="succeeded", report_id=rid)
        )
    return rid


async def test_analyze_video_starts_follows_and_returns_the_score(
    pg_engine: Engine, tmp_path: Path
) -> None:
    ws = _workspace(pg_engine)
    video_id = _video(pg_engine, ws, "my hook.mp4")
    server = _server(pg_engine, tmp_path, ws)
    async with Client(server) as client:
        listed = await client.call_tool("list_videos", {})
        assert listed.structured_content is not None
        assert [v["filename"] for v in listed.structured_content["videos"]] == ["my hook.mp4"]

        first = await client.call_tool("analyze_video", {"video_id": str(video_id)})
        assert not first.is_error
        got = first.structured_content
        assert got is not None
        assert got["analysis"] == "queued"
        assert got["started_now"] is True
        assert "one analysis" in got["next_step"]

        again = await client.call_tool("analyze_video", {"video_id": str(video_id)})
        assert again.structured_content is not None
        assert again.structured_content["started_now"] is False
        assert again.structured_content["job_id"] == got["job_id"]

        rid = _finish(pg_engine, ws, video_id, uuid.UUID(got["job_id"]))
        ready = await client.call_tool("analyze_video", {"video_id": str(video_id)})
        body = ready.structured_content
        assert body is not None
        assert body["analysis"] == "ready"
        assert body["report_id"] == str(rid)
        assert body["score"]["status"] in ("ok", "unavailable")
        assert body["evidence"]
        assert "90% interval" in body["next_step"]


async def test_analyze_video_is_refused_when_the_quota_is_used_up(
    pg_engine: Engine, tmp_path: Path
) -> None:
    ws = _workspace(pg_engine)
    queue = Queue(pg_engine)
    for i in range(5):
        queue.enqueue_analysis(ws, _video(pg_engine, ws, f"v{i}.mp4"))
    extra = _video(pg_engine, ws, "one too many.mp4")
    async with Client(_server(pg_engine, tmp_path, ws)) as client:
        result = await client.call_tool("analyze_video", {"video_id": str(extra)})
    assert result.is_error
    assert "5 analyses" in json.dumps([c.model_dump() for c in result.content])


async def test_another_workspaces_video_is_not_found(pg_engine: Engine, tmp_path: Path) -> None:
    owner, intruder = _workspace(pg_engine), _workspace(pg_engine)
    video_id = _video(pg_engine, owner, "private.mp4")
    async with Client(_server(pg_engine, tmp_path, intruder)) as client:
        result = await client.call_tool("analyze_video", {"video_id": str(video_id)})
        listed = await client.call_tool("list_videos", {})
    assert result.is_error
    assert listed.structured_content is not None
    assert listed.structured_content["videos"] == []
