"""M12 over HTTP: the Ledger's status, Google sign in round trip and links; the Arena's polls,
blind public voting, clips, results and preference export. Google and monid are fakes."""

from __future__ import annotations

import base64
import io
import json
import os
import urllib.parse
import uuid
import zipfile
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, update

from hooklab_api.main import create_app
from hooklab_api.routes import ledger as ledger_routes
from hooklab_core.config import Settings
from hooklab_core.db import repo
from hooklab_core.db.tables import reports, surgeon_runs
from hooklab_core.ledger.http import HttpResponse, Request
from hooklab_core.ledger.service import LedgerService, config_from_settings
from hooklab_core.queue import Queue
from hooklab_core.report import Report
from hooklab_core.scoring import ScoreResult
from hooklab_core.script import store as script_store
from hooklab_core.surgeon import store as surgeon_store

pytestmark = pytest.mark.integration

BASE = Path(__file__).resolve().parents[2] / "evals" / "agent_scenarios" / "base_report.json"
PUBLISHED = datetime(2026, 12, 5, 10, tzinfo=UTC)
VOTER = {"X-Hooklab-Voter": "voter-0123456789abcdef"}


def _json(status: int, body: Any) -> HttpResponse:
    return HttpResponse(status, json.dumps(body).encode())


def fake_google(request: Request) -> HttpResponse:
    url = urllib.parse.urlsplit(request.url)
    if url.path.endswith("/token"):
        return _json(200, {"access_token": "ya29.a", "refresh_token": "1//r", "expires_in": 3600})
    if url.path.endswith("/channels"):
        return _json(
            200,
            {
                "items": [
                    {
                        "id": "UC1",
                        "snippet": {"title": "My Channel"},
                        "contentDetails": {"relatedPlaylists": {"uploads": "UU1"}},
                    }
                ]
            },
        )
    if url.path.endswith("/playlistItems"):
        return _json(200, {"items": [{"contentDetails": {"videoId": "abc"}}]})
    if url.path.endswith("/videos"):
        return _json(
            200,
            {
                "items": [
                    {
                        "id": "abc",
                        "snippet": {"title": "My Short", "publishedAt": PUBLISHED.isoformat()},
                        "contentDetails": {"duration": "PT9S"},
                        "statistics": {"viewCount": "321"},
                    }
                ]
            },
        )
    if url.path.endswith("/reports"):
        return _json(
            200,
            {
                "columnHeaders": [
                    {"name": "elapsedVideoTimeRatio"},
                    {"name": "audienceWatchRatio"},
                ],
                "rows": [[0.5, 0.9], [0.6, 0.7]],
            },
        )
    return _json(404, {})


@pytest.fixture
def client(
    tmp_path: Path, pg_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    settings = Settings(
        cache_dir=tmp_path / "cache",
        storage_dir=tmp_path / "storage",
        allow_model_downloads=False,
        auto_migrate=False,
        google_client_id="cid",
        google_client_secret="secret",  # type: ignore[arg-type]  # noqa: S106 (a fake)
        token_key=base64.b64encode(os.urandom(32)).decode(),  # type: ignore[arg-type]
    )
    monkeypatch.setattr(
        ledger_routes,
        "_service",
        lambda db: LedgerService(
            db.engine, config_from_settings(db.settings), transport=fake_google
        ),
    )
    with TestClient(create_app(settings, engine=pg_engine)) as c:
        yield c


def _signup(client: TestClient, email: str = "me@example.com") -> tuple[dict[str, str], uuid.UUID]:
    r = client.post(
        "/v1/auth/signup",
        json={"email": email, "password": "a long passphrase", "workspace_name": "S"},
    )
    assert r.status_code == 201, r.text
    body = r.json()
    return {"Authorization": f"Bearer {body['token']}"}, uuid.UUID(body["workspace_id"])


def _report(engine: Engine, ws: uuid.UUID, *, scored: bool = True) -> tuple[uuid.UUID, uuid.UUID]:
    report = Report.model_validate(json.loads(BASE.read_text(encoding="utf-8")))
    if scored:
        report = report.model_copy(
            update={
                "score": ScoreResult(
                    status="ok",
                    tier="tier1",
                    model_version="tier1-test",
                    percentile=62.0,
                    interval_90=(30.0, 90.0),
                    out_of_distribution=False,
                    reason="",
                )
            }
        )
    video, _ = repo.upsert_video(
        engine,
        ws,
        sha256=uuid.uuid4().hex * 2,
        filename="hook.mp4",
        size_bytes=10,
        duration_s=9.0,
        storage_key=f"videos/{uuid.uuid4().hex}.mp4",
    )
    job = Queue(engine).enqueue(ws, video)
    with engine.begin() as conn:
        rid = repo.insert_report(conn, workspace_id=ws, video_id=video, job_id=job, report=report)
        conn.execute(
            update(reports)
            .where(reports.c.id == rid)
            .values(created_at=PUBLISHED - timedelta(days=1))
        )
    return rid, video


def test_ledger_status_without_google_setup(tmp_path: Path, pg_engine: Engine) -> None:
    settings = Settings(
        cache_dir=tmp_path / "cache",
        storage_dir=tmp_path / "storage",
        allow_model_downloads=False,
        auto_migrate=False,
    )
    with TestClient(create_app(settings, engine=pg_engine)) as c:
        auth, _ = _signup(c)
        body = c.get("/v1/ledger", headers=auth).json()
        assert body["google_ready"] is False
        assert body["calibration"]["retention"]["status"] == "not_enough"
        assert body["outliers"]["status"] == "not_enough_posts"
        assert body["outliers"]["needed"] == 8
        assert c.post("/v1/youtube/connect", headers=auth).status_code == 503
        listing = c.get("/v1/ledger/shorts", headers=auth).json()
        assert listing["source"] == "none"


def test_google_round_trip_then_link_a_short(client: TestClient, pg_engine: Engine) -> None:
    auth, ws = _signup(client)
    url = client.post("/v1/youtube/connect", headers=auth).json()["url"]
    state = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))["state"]

    cancelled = client.get(
        "/v1/youtube/callback",
        params={"error": "access_denied"},
        headers=auth,
        follow_redirects=False,
    )
    assert cancelled.status_code == 303
    assert cancelled.headers["location"].startswith("/ledger?error=")

    done = client.get(
        "/v1/youtube/callback",
        params={"state": state, "code": "c0de"},
        headers=auth,
        follow_redirects=False,
    )
    assert done.status_code == 303
    assert done.headers["location"] == "/ledger?connected=1"
    ledger = client.get("/v1/ledger", headers=auth).json()
    assert ledger["connection"]["channel_title"] == "My Channel"
    assert "1//r" not in json.dumps(ledger)

    rid, _ = _report(pg_engine, ws)
    shorts = client.get("/v1/ledger/shorts", headers=auth).json()
    assert shorts["source"] == "youtube"
    assert shorts["shorts"][0]["suggested_reports"] == [str(rid)]
    entry = client.post(
        "/v1/ledger/entries", json={"report_id": str(rid), "video_id": "abc"}, headers=auth
    )
    assert entry.status_code == 201, entry.text
    body = entry.json()
    assert body["pre_registered"] is True
    assert body["retention_status"] == "ok"
    # 5 s of a 9 s Short is elapsed ratio 5/9, between the rows at 0.5 (0.9) and 0.6 (0.7).
    assert body["watch_ratio_5s"] == pytest.approx(0.9 - 0.2 * (5 / 9 - 0.5) / 0.1)
    again = client.post(
        "/v1/ledger/entries", json={"report_id": str(rid), "video_id": "abc"}, headers=auth
    )
    assert again.status_code == 409
    assert client.post("/v1/ledger/refresh", headers=auth).status_code == 200
    exported = client.get("/v1/account/export", headers=auth)
    assert exported.status_code == 200
    with zipfile.ZipFile(io.BytesIO(exported.content)) as zf:
        names = set(zf.namelist())
        everything = "".join(zf.read(n).decode("utf-8") for n in names)
    assert {"youtube_connections.json", "ledger_entries.json", "arena_votes.json"} <= names
    assert "My Channel" in everything
    assert "_sealed" not in everything  # no token column leaves Hook Lab
    assert "1//r" not in everything
    assert "ya29" not in everything
    assert client.delete(f"/v1/ledger/entries/{body['id']}", headers=auth).status_code == 204
    assert client.delete("/v1/youtube/connection", headers=auth).status_code == 204
    assert client.get("/v1/ledger", headers=auth).json()["connection"] is None


def test_handles_are_validated(client: TestClient) -> None:
    auth, _ = _signup(client)
    assert (
        client.post("/v1/ledger/handle", json={"handle": "no spaces"}, headers=auth).status_code
        == 422
    )
    assert (
        client.post("/v1/ledger/handle", json={"handle": "@mine"}, headers=auth).status_code == 204
    )
    assert client.get("/v1/ledger", headers=auth).json()["handle"] == "@mine"
    assert client.delete("/v1/ledger/handle", headers=auth).status_code == 204


def test_arena_poll_from_a_script_run_with_blind_public_votes(
    client: TestClient, pg_engine: Engine
) -> None:
    auth, ws = _signup(client)
    run = script_store.save_run(
        pg_engine,
        ws,
        None,
        "s",
        {"hook": "Original hook", "rewrites": [{"text": "Better hook", "beats_original": True}]},
    )
    created = client.post(
        "/v1/arena/polls", json={"kind": "script", "run_id": str(run)}, headers=auth
    )
    assert created.status_code == 201, created.text
    poll = created.json()
    token = poll["token"]
    assert poll["path"] == f"/a/{token}"

    assert client.get(f"/v1/arena/public/{token}").status_code == 422  # no voter id
    assert (
        client.get(f"/v1/arena/public/{token}", headers={"X-Hooklab-Voter": "x"}).status_code == 400
    )
    view = client.get(f"/v1/arena/public/{token}", headers=VOTER).json()
    blind = json.dumps(view)
    assert "proven" not in blind
    assert "label" not in blind
    assert "role" not in blind
    pair = view["pair"]
    winner = 1 if 1 in (pair["left"], pair["right"]) else pair["left"]
    after = client.post(
        f"/v1/arena/public/{token}/votes", json={**pair, "winner": winner}, headers=VOTER
    )
    assert after.status_code == 200
    assert after.json()["pair"] is None  # two items: one pair, done
    repeat = client.post(
        f"/v1/arena/public/{token}/votes", json={**pair, "winner": winner}, headers=VOTER
    )
    assert repeat.status_code == 409

    results = client.get(f"/v1/arena/polls/{poll['id']}", headers=auth).json()
    assert results["votes"] == 1
    assert results["poll"]["items"][1]["proven"] is True
    assert results["votes_needed_60_40"] == 97
    assert results["min_voters"] == 5
    assert results["beat_original"][0]["ci_low"] is None  # one person cannot settle it
    lines = client.get("/v1/arena/preferences.jsonl", headers=auth).text.strip().splitlines()
    assert json.loads(lines[0])["chosen"] == "Better hook"

    assert client.post(f"/v1/arena/polls/{poll['id']}/close", headers=auth).status_code == 204
    closed = client.get(f"/v1/arena/public/{token}", headers=VOTER).json()
    assert closed["open"] is False
    assert closed["pair"] is None
    assert client.get("/v1/arena/public/not-a-token", headers=VOTER).status_code == 404


def test_surgeon_poll_clips_are_served_only_while_open(
    client: TestClient, pg_engine: Engine, tmp_path: Path
) -> None:
    auth, ws = _signup(client)
    rid, video = _report(pg_engine, ws, scored=False)
    run_id, _ = surgeon_store.create_run(pg_engine, workspace_id=ws, report_id=rid, video_id=video)
    with pg_engine.begin() as conn:
        conn.execute(
            update(surgeon_runs)
            .where(surgeon_runs.c.id == run_id)
            .values(
                result={
                    "status": "ok",
                    "original": {"score": 40.0, "file": "original.mp4"},
                    "variants": [
                        {
                            "id": "v1",
                            "file": "v1.mp4",  # as Hook Surgeon records it
                            "proven": True,
                            "score": 55.0,
                            "labels": ["Cold open"],
                        }
                    ],
                }
            )
        )
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"\x00\x00\x00\x18ftypmp42fake")
    storage = client.app.state.hooklab.storage  # type: ignore[attr-defined]
    storage.put_file(surgeon_store.run_key(run_id, "v1.mp4"), clip)

    poll = client.post(
        "/v1/arena/polls", json={"kind": "surgeon", "run_id": str(run_id)}, headers=auth
    ).json()
    token = poll["token"]
    media = client.get(f"/v1/arena/public/{token}/items/1/media")
    assert media.status_code == 200
    assert media.headers["content-type"] == "video/mp4"
    assert client.get(f"/v1/arena/public/{token}/items/0/media").status_code == 404  # no file
    assert client.get(f"/v1/arena/public/{token}/items/7/media").status_code == 404
    client.post(f"/v1/arena/polls/{poll['id']}/close", headers=auth)
    assert client.get(f"/v1/arena/public/{token}/items/1/media").status_code == 404
