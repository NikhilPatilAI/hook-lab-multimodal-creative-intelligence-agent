"""Agent runs, chat and API keys over HTTP on Postgres (M8).

Includes the DoD's second half at the HTTP level: a run paused on a question is resumed through
a brand new app instance (new lifespan, new checkpointer pool) after the first one shut down.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from hooklab_api.main import create_app
from hooklab_core.agent.scenarios import SyntheticScore, load_base_report, scenario_report
from hooklab_core.auth import hash_token
from hooklab_core.config import Settings
from hooklab_core.db import repo
from hooklab_core.queue import Queue
from hooklab_core.report import Report

pytestmark = pytest.mark.integration

BASE = Path(__file__).resolve().parents[2] / "evals" / "agent_scenarios" / "base_report.json"
OOD = SyntheticScore(
    hold_rate_5s=58.0, interval_90=(50.0, 66.0), percentile=55.0, out_of_distribution=True
)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        cache_dir=tmp_path / "cache",
        storage_dir=tmp_path / "storage",
        allow_model_downloads=False,
        auto_migrate=False,
        anthropic_api_key=None,
        gemini_api_key=None,
    )


@pytest.fixture
def client(settings: Settings, pg_engine: Engine) -> Iterator[TestClient]:
    with TestClient(create_app(settings, engine=pg_engine)) as test_client:
        yield test_client


def _signup(client: TestClient, email: str) -> tuple[dict[str, str], uuid.UUID]:
    response = client.post(
        "/v1/auth/signup",
        json={"email": email, "password": "a long passphrase", "workspace_name": "Studio"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {"Authorization": f"Bearer {body['token']}"}, uuid.UUID(body["workspace_id"])


def _seed_report(engine: Engine, workspace_id: uuid.UUID, report: Report) -> uuid.UUID:
    video_id, _ = repo.upsert_video(
        engine,
        workspace_id,
        sha256=uuid.uuid4().hex * 2,
        filename="hook.mp4",
        size_bytes=1000,
        duration_s=report.timeline.video.duration_s,
        storage_key=f"videos/{uuid.uuid4().hex}.mp4",
    )
    job_id = Queue(engine).enqueue(workspace_id, video_id)
    with engine.begin() as conn:
        return repo.insert_report(
            conn, workspace_id=workspace_id, video_id=video_id, job_id=job_id, report=report
        )


def test_analysis_without_a_key_uses_the_template(client: TestClient, pg_engine: Engine) -> None:
    auth, ws = _signup(client, "a@example.com")
    report_id = _seed_report(pg_engine, ws, load_base_report(BASE))
    response = client.post(f"/v1/reports/{report_id}/analysis-runs", json={}, headers=auth)
    assert response.status_code == 201, response.text
    run = response.json()
    assert run["status"] == "done"
    assert run["analysis"]["diagnosis_source"] == "template"
    assert run["analysis"]["score"]["status"] == "unavailable"
    assert run["cost_inr"] == 0
    kinds = [e["kind"] for e in run["trace"]]
    assert kinds[:2] == ["tool", "tool"]
    assert "done" in kinds
    assert all("args" not in e for e in run["trace"])
    runs = client.get(f"/v1/reports/{report_id}/agent-runs", headers=auth).json()
    assert [(r["kind"], r["status"]) for r in runs] == [("analyze", "done")]


def test_interrupt_resumes_through_a_restarted_app(settings: Settings, pg_engine: Engine) -> None:
    with TestClient(create_app(settings, engine=pg_engine)) as first:
        auth, ws = _signup(first, "b@example.com")
        report_id = _seed_report(pg_engine, ws, scenario_report(load_base_report(BASE), OOD))
        paused = first.post(f"/v1/reports/{report_id}/analysis-runs", json={}, headers=auth).json()
    assert paused["status"] == "interrupted"
    assert paused["interrupt"]["type"] == "question"
    thread = paused["thread_id"]

    with TestClient(create_app(settings, engine=pg_engine)) as second:
        seen = second.get(f"/v1/agent-runs/{thread}", headers=auth).json()
        assert seen["status"] == "interrupted"
        assert seen["interrupt"] == paused["interrupt"]
        done = second.post(
            f"/v1/agent-runs/{thread}/resume",
            json={"answer": "A street food reel for students in Pune."},
            headers=auth,
        )
        assert done.status_code == 200, done.text
        again = second.post(f"/v1/agent-runs/{thread}/resume", json={"answer": "x"}, headers=auth)
    body = done.json()
    assert body["status"] == "done"
    assert body["analysis"]["context"] == "A street food reel for students in Pune."
    assert body["analysis"]["score"]["out_of_distribution"] is True
    assert again.status_code == 409


def test_chat_keeps_its_thread_and_stays_in_the_workspace(
    client: TestClient, pg_engine: Engine
) -> None:
    auth, ws = _signup(client, "c@example.com")
    report_id = _seed_report(pg_engine, ws, load_base_report(BASE))
    first = client.post(
        f"/v1/reports/{report_id}/chat", json={"question": "Why do viewers leave?"}, headers=auth
    ).json()
    assert first["kind"] == "chat"
    assert first["turns"][0]["source"] == "template"
    assert "ev.leading_silence" in first["turns"][0]["evidence_ids"]
    second = client.post(
        f"/v1/reports/{report_id}/chat",
        json={"question": "Is my caption readable?", "thread_id": first["thread_id"]},
        headers=auth,
    ).json()
    assert second["thread_id"] == first["thread_id"]
    assert [t["question"] for t in second["turns"]] == [
        "Why do viewers leave?",
        "Is my caption readable?",
    ]

    other_auth, _ = _signup(client, "d@example.com")
    assert client.get(f"/v1/agent-runs/{first['thread_id']}", headers=other_auth).status_code == 404
    stolen = client.post(
        f"/v1/reports/{report_id}/chat", json={"question": "hi"}, headers=other_auth
    )
    assert stolen.status_code == 404
    blank = client.post(f"/v1/reports/{report_id}/chat", json={"question": "  "}, headers=auth)
    assert blank.status_code == 422
    assert client.post(f"/v1/reports/{report_id}/chat", json={"question": "hi"}).status_code == 401


def test_api_keys_are_shown_once_and_revocable(client: TestClient, pg_engine: Engine) -> None:
    auth, ws = _signup(client, "e@example.com")
    created = client.post("/v1/api-keys", json={"name": "Claude Desktop"}, headers=auth)
    assert created.status_code == 201, created.text
    key = created.json()["key"]
    assert key.startswith("hlk_")
    principal = repo.principal_for_api_key(pg_engine, hash_token(key))
    assert principal is not None
    assert principal.workspace_id == ws
    listed = client.get("/v1/api-keys", headers=auth).json()
    assert [k["name"] for k in listed] == ["Claude Desktop"]
    assert "key" not in listed[0]
    # An MCP key is not a session: REST refuses it, so a leaked key cannot mint more keys.
    mcp_auth = {"Authorization": f"Bearer {key}"}
    assert client.get("/v1/api-keys", headers=mcp_auth).status_code == 401
    assert client.post("/v1/api-keys", json={"name": "x"}, headers=mcp_auth).status_code == 401
    key_id = created.json()["id"]
    assert client.delete(f"/v1/api-keys/{key_id}", headers=auth).status_code == 204
    assert client.delete(f"/v1/api-keys/{key_id}", headers=auth).status_code == 404
    assert repo.principal_for_api_key(pg_engine, hash_token(key)) is None
