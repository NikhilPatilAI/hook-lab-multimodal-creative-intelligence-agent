"""Every API route that takes an id answers 404 to another workspace, whatever the method.

The test walks the app's own route table, so a new route with an id is checked the day it is
added. A new kind of id fails the test until its owner's resource is added to ``_owned``.
"""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from hooklab_api.main import create_app
from hooklab_core import share
from hooklab_core.arena import service as arena
from hooklab_core.config import Settings
from hooklab_core.db import repo
from hooklab_core.db.tables import ledger_entries
from hooklab_core.queue import Queue
from hooklab_core.report import Report
from hooklab_core.script import store as script_store
from hooklab_core.script.voice import VoiceDoc, build_profile
from hooklab_core.surgeon import store as surgeon_store

pytestmark = pytest.mark.integration

BASE = Path(__file__).resolve().parents[2] / "evals" / "agent_scenarios" / "base_report.json"
BODIES = {
    "/v1/reports/{report_id}/analysis-runs": {},
    "/v1/agent-runs/{thread_id}/resume": {"answer": "a cooking reel"},
    "/v1/reports/{report_id}/chat": {"question": "Why do viewers drop off?"},
    "/v1/surgeon/{run_id}/export": {"variant_id": "var1"},
    "/v1/voice-tests/{test_id}": {"choice": 0},
}
# Public by design: the token is the capability (F10). Checked in test_startup_api instead.
PUBLIC = {
    "/v1/share/{share_token}",
    "/v1/arena/public/{poll_token}",
    "/v1/arena/public/{poll_token}/votes",
    "/v1/arena/public/{poll_token}/items/{index}/media",
}


@pytest.fixture
def client(tmp_path: Path, pg_engine: Engine) -> Iterator[TestClient]:
    settings = Settings(
        cache_dir=tmp_path / "cache",
        storage_dir=tmp_path / "storage",
        allow_model_downloads=False,
        auto_migrate=False,
    )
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


def _owned(
    client: TestClient, engine: Engine, auth: dict[str, str], ws: uuid.UUID
) -> dict[str, str]:
    """One resource of every kind, owned by ``ws``, keyed by the path parameter that names it."""
    report = Report.model_validate(json.loads(BASE.read_text(encoding="utf-8")))
    video_id, _ = repo.upsert_video(
        engine,
        ws,
        sha256=uuid.uuid4().hex * 2,
        filename="hook.mp4",
        size_bytes=1000,
        duration_s=report.timeline.video.duration_s,
        storage_key=f"videos/{uuid.uuid4().hex}.mp4",
    )
    job_id = Queue(engine).enqueue(ws, video_id)
    with engine.begin() as conn:
        report_id = repo.insert_report(
            conn, workspace_id=ws, video_id=video_id, job_id=job_id, report=report
        )
    thread_id = repo.create_agent_thread(engine, ws, report_id, "analyze")
    run_id, _ = surgeon_store.create_run(
        engine, workspace_id=ws, report_id=report_id, video_id=video_id
    )
    with engine.begin() as conn:
        surgeon_store.save_result(
            conn,
            run_id,
            {
                "status": "ok",
                "reason": "",
                "noise_margin": 0.5,
                "original": {"score": 50.0, "interval_90": [10.0, 90.0], "file": "original.mp4"},
                "variants": [
                    {
                        "id": "var1",
                        "edits": [{"kind": "punch_in"}],
                        "labels": ["Punch-in zoom"],
                        "descriptions": [""],
                        "score": 51.0,
                        "gain": None,
                        "out_of_distribution": False,
                        "proven": False,
                        "file": "v1.mp4",
                    }
                ],
            },
        )
    profile = build_profile([VoiceDoc(name="old.txt", text="Arre yaar, suno. Seedhi baat.")])
    voice_id = script_store.create_voice(engine, ws, "Mine", profile, None)
    script_run_id = script_store.save_run(engine, ws, voice_id, "Hi", {"hook": "Hi"})
    test = script_store.create_test(engine, ws, script_run_id, voice_id, ["a", "b"], 0)
    _, link = share.create(engine, ws, report_id)
    _, poll = arena.create_from_surgeon(engine, ws, run_id)
    with engine.begin() as conn:
        entry_id = conn.execute(
            ledger_entries.insert()
            .values(
                workspace_id=ws,
                report_id=report_id,
                youtube_video_id="abc",
                title="Short",
                published_at=datetime.now(UTC),
                duration_s=20.0,
                pre_registered=True,
            )
            .returning(ledger_entries.c.id)
        ).scalar_one()
    key = client.post("/v1/api-keys", json={"name": "owner key"}, headers=auth)
    assert key.status_code == 201, key.text
    return {
        "video_id": str(video_id),
        "job_id": str(job_id),
        "report_id": str(report_id),
        "thread_id": str(thread_id),
        "key_id": key.json()["id"],
        "run_id": str(run_id),
        "name": "original",
        "voice_id": str(voice_id),
        "script_run_id": str(script_run_id),
        "test_id": str(test.id),
        "link_id": str(link.id),
        "poll_id": str(poll.id),
        "entry_id": str(entry_id),
    }


def _id_routes(client: TestClient) -> list[tuple[str, str]]:
    """Every operation whose path takes an id, read from the published OpenAPI schema (FastAPI
    nests included routers, so the schema is the reliable list of what clients can call)."""
    paths = client.get("/openapi.json").json()["paths"]
    return [
        (method.upper(), path)
        for path, operations in paths.items()
        if "{" in path
        for method in operations
    ]


def test_every_id_route_hides_other_workspaces(client: TestClient, pg_engine: Engine) -> None:
    owner_auth, owner_ws = _signup(client, "owner@example.com")
    owned = _owned(client, pg_engine, owner_auth, owner_ws)
    intruder, _ = _signup(client, "intruder@example.com")

    routes = _id_routes(client)
    assert len(routes) >= 10, routes
    leaks = []
    for method, path in routes:
        if path in PUBLIC:
            continue
        params = re.findall(r"{(\w+)}", path)
        unknown = [p for p in params if p not in owned]
        assert not unknown, f"{method} {path}: add an owned resource for {unknown}"
        url = path.format(**owned)
        body = BODIES.get(path)
        response = client.request(method, url, headers=intruder, json=body)
        if response.status_code != 404:
            leaks.append((method, path, response.status_code))
    assert leaks == []

    # The owner can still reach what the intruder could not, so the 404s were about ownership.
    assert client.get(f"/v1/reports/{owned['report_id']}", headers=owner_auth).status_code == 200
    assert client.get(f"/v1/videos/{owned['video_id']}", headers=owner_auth).status_code == 200
    assert client.get(f"/v1/jobs/{owned['job_id']}", headers=owner_auth).status_code == 200
    run = client.get(f"/v1/agent-runs/{owned['thread_id']}", headers=owner_auth)
    assert run.status_code == 200
