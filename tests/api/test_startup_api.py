"""M13 over HTTP: 402 when the quota is used up, the usage meter, the stub checkout, cancel,
share links with their public view, export and deletion."""

from __future__ import annotations

import io
import json
import uuid
import zipfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from hooklab_api.main import create_app
from hooklab_core.config import Settings
from hooklab_core.db import repo
from hooklab_core.queue import Queue
from hooklab_core.report import Report

pytestmark = pytest.mark.integration

BASE = Path(__file__).resolve().parents[2] / "evals" / "agent_scenarios" / "base_report.json"
PASSWORD = "a long passphrase"  # noqa: S105 (a test fixture, not a secret)


def _client(tmp_path: Path, engine: Engine, **extra: object) -> TestClient:
    settings = Settings(
        cache_dir=tmp_path / "cache",
        storage_dir=tmp_path / "storage",
        allow_model_downloads=False,
        auto_migrate=False,
        **extra,  # type: ignore[arg-type]
    )
    return TestClient(create_app(settings, engine=engine))


@pytest.fixture
def client(tmp_path: Path, pg_engine: Engine) -> Iterator[TestClient]:
    with _client(tmp_path, pg_engine) as c:
        yield c


def _signup(client: TestClient, email: str = "me@example.com") -> tuple[dict[str, str], uuid.UUID]:
    r = client.post(
        "/v1/auth/signup", json={"email": email, "password": PASSWORD, "workspace_name": "S"}
    )
    assert r.status_code == 201, r.text
    body = r.json()
    return {"Authorization": f"Bearer {body['token']}"}, uuid.UUID(body["workspace_id"])


def _video(engine: Engine, ws: uuid.UUID) -> uuid.UUID:
    video_id, _ = repo.upsert_video(
        engine,
        ws,
        sha256=uuid.uuid4().hex * 2,
        filename="hook.mp4",
        size_bytes=10,
        duration_s=8.0,
        storage_key=f"videos/{uuid.uuid4().hex}.mp4",
    )
    return video_id


def _report(engine: Engine, ws: uuid.UUID) -> uuid.UUID:
    report = Report.model_validate(json.loads(BASE.read_text(encoding="utf-8")))
    video = _video(engine, ws)
    job = Queue(engine).enqueue(ws, video)
    with engine.begin() as conn:
        return repo.insert_report(conn, workspace_id=ws, video_id=video, job_id=job, report=report)


def test_an_upload_over_the_quota_gets_402_before_the_body_is_read(
    client: TestClient, pg_engine: Engine
) -> None:
    auth, ws = _signup(client)
    for _ in range(5):
        Queue(pg_engine).enqueue_analysis(ws, _video(pg_engine, ws))
    r = client.post(
        "/v1/videos?filename=clip.mp4",
        content=b"not even a video",
        headers={**auth, "Content-Type": "application/octet-stream"},
    )
    assert r.status_code == 402
    assert "5 analyses" in r.json()["detail"]
    assert r.headers["X-Hooklab-Quota"] == "analyses"


def test_the_usage_meter_and_plans(client: TestClient, pg_engine: Engine) -> None:
    auth, ws = _signup(client)
    Queue(pg_engine).enqueue_analysis(ws, _video(pg_engine, ws))
    body = client.get("/v1/usage", headers=auth).json()
    assert body["plan"]["name"] == "free"
    assert {m["metric"]: (m["used"], m["limit"]) for m in body["meters"]} == {
        "analyses": (1, 5),
        "surgeon_runs": (0, 3),
    }
    assert body["analysis_api_inr"] == 0.0
    assert body["payments_live"] is False
    assert [p["name"] for p in body["plans"]] == ["free", "creator", "agency"]
    assert {p["kind"] for p in body["previews"]} == {"agent", "chat", "script"}


def test_the_stub_checkout_charges_nothing_and_changes_nothing(client: TestClient) -> None:
    auth, _ = _signup(client)
    order = client.post("/v1/billing/checkout", json={"plan": "creator"}, headers=auth)
    assert order.status_code == 201
    assert order.json()["live"] is False
    assert "no money" in order.json()["message"]
    assert order.json()["amount_inr"] == 499
    r = client.post(
        "/v1/billing/confirm", json={"order_id": order.json()["order_id"]}, headers=auth
    )
    assert r.status_code == 503
    assert client.get("/v1/usage", headers=auth).json()["plan"]["name"] == "free"
    assert (
        client.post("/v1/billing/checkout", json={"plan": "free"}, headers=auth).status_code == 422
    )


def test_the_stub_grants_a_plan_only_when_switched_on(tmp_path: Path, pg_engine: Engine) -> None:
    with _client(tmp_path, pg_engine, billing_stub_grants=True) as c:
        auth, _ = _signup(c)
        order = c.post("/v1/billing/checkout", json={"plan": "agency"}, headers=auth).json()
        r = c.post("/v1/billing/confirm", json={"order_id": order["order_id"]}, headers=auth)
        assert r.status_code == 200
        assert r.json()["plan"]["name"] == "agency"
        again = c.post("/v1/billing/confirm", json={"order_id": order["order_id"]}, headers=auth)
        assert again.status_code == 404  # an order is used once


def test_cancel_a_queued_analysis(client: TestClient, pg_engine: Engine) -> None:
    auth, ws = _signup(client)
    job = Queue(pg_engine).enqueue_analysis(ws, _video(pg_engine, ws))
    r = client.post(f"/v1/jobs/{job}/cancel", headers=auth)
    assert r.json() == {"job_id": str(job), "status": "cancelled"}
    assert client.get(f"/v1/jobs/{job}", headers=auth).json()["status"] == "cancelled"
    meters = client.get("/v1/usage", headers=auth).json()["meters"]
    assert meters[0]["used"] == 0


def test_share_links_round_trip(client: TestClient, pg_engine: Engine) -> None:
    auth, ws = _signup(client)
    rid = _report(pg_engine, ws)
    made = client.post(f"/v1/reports/{rid}/share-links", headers=auth)
    assert made.status_code == 201
    token, path = made.json()["token"], made.json()["path"]
    assert path == f"/s/{token}"

    public = client.get(f"/v1/share/{token}")  # no sign-in
    assert public.status_code == 200
    body = public.json()
    assert body["score_status"] in ("ok", "unavailable")
    assert "filename" not in body
    assert "transcript" not in json.dumps(body)

    listed = client.get(f"/v1/reports/{rid}/share-links", headers=auth).json()
    assert [link["id"] for link in listed] == [made.json()["id"]]
    assert "token" not in listed[0]
    assert client.delete(f"/v1/share-links/{listed[0]['id']}", headers=auth).status_code == 204
    assert client.get(f"/v1/share/{token}").status_code == 404


def test_export_then_delete_the_account(client: TestClient, pg_engine: Engine) -> None:
    auth, ws = _signup(client)
    _report(pg_engine, ws)
    export = client.get("/v1/account/export", headers=auth)
    assert export.status_code == 200
    assert export.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(export.content)) as zf:
        assert len(json.loads(zf.read("reports.json"))) == 1

    wrong = client.post(
        "/v1/account/delete",
        json={"password": "not it at all", "confirm": "delete my account"},
        headers=auth,
    )
    assert wrong.status_code == 403
    unconfirmed = client.post("/v1/account/delete", json={"password": PASSWORD}, headers=auth)
    assert unconfirmed.status_code == 422
    done = client.post(
        "/v1/account/delete",
        json={"password": PASSWORD, "confirm": "delete my account"},
        headers=auth,
    )
    assert done.status_code == 200
    assert done.json()["workspaces"] == 1
    assert client.get("/v1/me", headers=auth).status_code == 401
    login = client.post("/v1/auth/login", json={"email": "me@example.com", "password": PASSWORD})
    assert login.status_code == 401


def test_the_report_checklist_comes_from_the_measured_asset(
    client: TestClient, pg_engine: Engine
) -> None:
    auth, ws = _signup(client)
    rid = _report(pg_engine, ws)
    body = client.get(f"/v1/reports/{rid}/checklist", headers=auth).json()
    assert body["status"] == "ok"
    assert len(body["items"]) == 6
    for item in body["items"]:
        if item["shown"]:
            assert item["ci_low_points"] > 0 or item["ci_high_points"] < 0
    measured_types = {"question", "number", "you", "command", "story", "curiosity"}
    for hook_type in body["hook_types"]:
        assert hook_type["type"] in measured_types
        assert hook_type["label"]
        if hook_type["mean_points"] is not None:
            assert hook_type["mean_ci_low_points"] <= hook_type["mean_points"]
            assert hook_type["mean_points"] <= hook_type["mean_ci_high_points"]
