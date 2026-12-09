"""The HTTP API end to end on Postgres: sign up, upload, progress over SSE, report, isolation.

A worker with fast stub engines processes the jobs in the test process.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from hooklab_api.main import create_app
from hooklab_core.config import Settings
from hooklab_core.jobs import AnalysisRunner
from hooklab_core.perception.pipeline import Engines
from hooklab_core.queue import Queue
from hooklab_core.scoring import NoModelScorer
from hooklab_core.storage import LocalStorage
from hooklab_core.synth.fixtures import FIXTURES, render_fixture
from hooklab_worker.main import Worker

from ..integration.helpers import StubAsr, StubOcr

pytestmark = [pytest.mark.integration, pytest.mark.media]


@pytest.fixture(scope="module")
def clip(tmp_path_factory: pytest.TempPathFactory) -> Path:
    spec = next(f for f in FIXTURES if f.name == "slow_start")
    return render_fixture(spec, tmp_path_factory.mktemp("fx"), tts=None).path


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        cache_dir=tmp_path / "cache",
        storage_dir=tmp_path / "storage",
        allow_model_downloads=False,
        max_upload_mb=5,
        auto_migrate=False,
    )


@pytest.fixture
def client(settings: Settings, pg_engine: Engine) -> Iterator[TestClient]:
    with TestClient(create_app(settings, engine=pg_engine)) as test_client:
        yield test_client


@pytest.fixture
def worker(settings: Settings, pg_engine: Engine) -> Worker:
    runner = AnalysisRunner(
        engine=pg_engine,
        storage=LocalStorage(settings.storage_dir),
        settings=settings,
        engines=Engines(asr=StubAsr(), ocr=StubOcr(), faces=None),
        scorer=NoModelScorer(),
        queue=Queue(pg_engine),
    )
    return Worker(runner, worker_id="api-test", poll_s=0.05, heartbeat_s=0.5)


def _signup(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/v1/auth/signup",
        json={"email": email, "password": "a long passphrase", "workspace_name": "Studio"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


def _upload(client: TestClient, auth: dict[str, str], clip: Path, name: str = "hook.mp4") -> dict:
    response = client.post(
        "/v1/videos",
        params={"filename": name},
        content=clip.read_bytes(),
        headers={**auth, "Content-Type": "application/octet-stream"},
    )
    assert response.status_code == 202, response.text
    return dict(response.json())


def _sse(client: TestClient, url: str, auth: dict[str, str], **headers: str) -> list[dict]:
    events: list[dict] = []
    current: dict = {}
    with client.stream("GET", url, headers={**auth, **headers}) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        for line in response.iter_lines():
            if not line:
                if current:
                    events.append(current)
                current = {}
            elif line.startswith(("event:", "id:", "data:")):
                field, _, value = line.partition(":")
                current[field] = value.strip()
    if current:
        events.append(current)
    return events


def test_upload_to_report_with_live_progress_and_a_cached_reupload(
    client: TestClient, worker: Worker, clip: Path
) -> None:
    auth = _signup(client, "creator@example.com")
    first = _upload(client, auth, clip)
    assert first["reused_video"] is False
    job = client.get(f"/v1/jobs/{first['job_id']}", headers=auth).json()
    assert job["status"] == "queued"

    assert worker.run_once()
    job = client.get(f"/v1/jobs/{first['job_id']}", headers=auth).json()
    assert job["status"] == "succeeded"

    events = _sse(client, f"/v1/jobs/{first['job_id']}/events", auth)
    stages = [json.loads(e["data"])["stage"] for e in events if e.get("event") == "stage"]
    assert {"validate", "normalize", "visual", "keyframes", "asr", "score"} <= set(stages)
    assert events[-1]["event"] == "done"
    assert json.loads(events[-1]["data"])["status"] == "succeeded"
    ids = [int(e["id"]) for e in events if "id" in e]
    assert ids == sorted(ids)

    resumed = _sse(
        client, f"/v1/jobs/{first['job_id']}/events", auth, **{"Last-Event-ID": str(ids[-2])}
    )
    assert [e.get("event") for e in resumed] == ["stage", "done"]

    report = client.get(f"/v1/reports/{job['report_id']}", headers=auth).json()
    assert report["score"]["status"] == "unavailable"
    assert report["score"]["hold_rate_5s"] is None
    assert report["timeline"]["video"]["filename"] == "hook.mp4"
    assert report["limitations"]

    second = _upload(client, auth, clip, name="hook again.mp4")
    assert second["video_id"] == first["video_id"]
    assert second["reused_video"] is True
    assert worker.run_once()
    again = client.get(f"/v1/jobs/{second['job_id']}", headers=auth).json()
    cached = client.get(f"/v1/reports/{again['report_id']}", headers=auth).json()
    assert {s["name"] for s in cached["timeline"]["stages"] if s["cached"]} >= {
        "visual",
        "audio",
        "keyframes",
        "asr",
    }
    video = client.get(f"/v1/videos/{first['video_id']}", headers=auth).json()
    assert video["filename"] == "hook.mp4"
    assert video["size_bytes"] == clip.stat().st_size


def test_another_workspace_sees_nothing(client: TestClient, worker: Worker, clip: Path) -> None:
    owner = _signup(client, "owner@example.com")
    stranger = _signup(client, "stranger@example.com")
    upload = _upload(client, owner, clip)
    assert worker.run_once()
    report_id = client.get(f"/v1/jobs/{upload['job_id']}", headers=owner).json()["report_id"]
    for url in (
        f"/v1/jobs/{upload['job_id']}",
        f"/v1/jobs/{upload['job_id']}/events",
        f"/v1/reports/{report_id}",
        f"/v1/videos/{upload['video_id']}",
    ):
        assert client.get(url, headers=stranger).status_code == 404, url
    assert client.get(f"/v1/jobs/{uuid.uuid4()}", headers=owner).status_code == 404


@pytest.mark.parametrize(
    "headers",
    [{}, {"Authorization": "Bearer hl_not-a-real-token"}, {"Authorization": "Basic abc"}],
)
def test_data_routes_need_a_valid_token(client: TestClient, headers: dict[str, str]) -> None:
    response = client.get(f"/v1/jobs/{uuid.uuid4()}", headers=headers)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_login_logout_and_account_rules(client: TestClient) -> None:
    _signup(client, "a@example.com")
    duplicate = client.post(
        "/v1/auth/signup", json={"email": "A@Example.com", "password": "another long one"}
    )
    assert duplicate.status_code == 409
    weak = client.post("/v1/auth/signup", json={"email": "b@example.com", "password": "short"})
    assert weak.status_code == 422
    bad_email = client.post(
        "/v1/auth/signup", json={"email": "not-an-email", "password": "a long passphrase"}
    )
    assert bad_email.status_code == 422
    wrong = client.post(
        "/v1/auth/login", json={"email": "a@example.com", "password": "wrong password!"}
    )
    unknown = client.post(
        "/v1/auth/login", json={"email": "nobody@example.com", "password": "a long passphrase"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    login = client.post(
        "/v1/auth/login", json={"email": " A@example.com ", "password": "a long passphrase"}
    )
    assert login.status_code == 200
    auth = {"Authorization": f"Bearer {login.json()['token']}"}
    assert client.get("/v1/me", headers=auth).status_code == 200
    assert client.post("/v1/auth/logout", headers=auth).status_code == 204
    assert client.get("/v1/me", headers=auth).status_code == 401


def test_bad_uploads_are_rejected_before_any_job(client: TestClient, clip: Path) -> None:
    auth = _signup(client, "u@example.com")

    def post(name: str, body: bytes) -> int:
        return client.post(
            "/v1/videos", params={"filename": name}, content=body, headers=auth
        ).status_code

    assert post("notes.txt", b"hello") == 415
    assert post("empty.mp4", b"") == 400
    assert post("fake.mp4", b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 2048) == 422
    assert post("script.mp4", b"#!/bin/sh\necho hi\n" * 10) == 415
    assert post("huge.mp4", clip.read_bytes() + b"\x00" * (6 * 1024 * 1024)) == 413


def test_readyz_checks_database_and_storage(client: TestClient) -> None:
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "checks": {"database": "ok", "storage": "ok"}}
