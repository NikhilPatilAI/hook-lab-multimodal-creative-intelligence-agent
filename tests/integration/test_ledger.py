"""Prediction Ledger: Google sign in with sealed tokens, the creator's Shorts, links made before
posting, watch ratio at 5 s, public counts from monid, calibration. Google and monid are fakes."""

from __future__ import annotations

import base64
import json
import os
import urllib.parse
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, insert, select, text, update

from hooklab_core.db import repo
from hooklab_core.db.tables import ledger_entries, oauth_states, reports, users, youtube_connections
from hooklab_core.ledger.http import HttpResponse, Request
from hooklab_core.ledger.service import LedgerConfig, LedgerError, LedgerService
from hooklab_core.queue import Queue
from hooklab_core.report import Report
from hooklab_core.scoring import ScoreResult

from .helpers import make_video, make_workspace

pytestmark = pytest.mark.integration

BASE = Path(__file__).resolve().parents[2] / "evals" / "agent_scenarios" / "base_report.json"
KEY = base64.b64encode(os.urandom(32)).decode()
T0 = datetime(2026, 12, 1, 12, tzinfo=UTC)


def _json(status: int, body: Any) -> HttpResponse:
    return HttpResponse(status, json.dumps(body).encode())


class FakeGoogleAndMonid:
    """Google token, Data and Analytics endpoints plus monid's run endpoint, in memory."""

    def __init__(self) -> None:
        self.shorts: list[dict[str, Any]] = []
        self.curves: dict[str, list[list[float]]] = {}
        self.issued = 0
        self.revoked: list[str] = []
        self.refreshes = 0
        self.monid_calls = 0

    def add_short(self, vid: str, published: datetime, duration_s: int, views: int) -> None:
        self.shorts.append(
            {
                "id": vid,
                "snippet": {"title": f"Short {vid}", "publishedAt": published.isoformat()},
                "contentDetails": {"duration": f"PT{duration_s}S"},
                "statistics": {"viewCount": str(views)},
            }
        )

    def __call__(self, request: Request) -> HttpResponse:
        url = urllib.parse.urlsplit(request.url)
        q = dict(urllib.parse.parse_qsl(url.query))
        if url.path.endswith("/token"):
            body = dict(urllib.parse.parse_qsl((request.body or b"").decode()))
            self.issued += 1
            if body["grant_type"] == "refresh_token":
                self.refreshes += 1
                assert body["refresh_token"] == "1//refresh"  # noqa: S105
                return _json(200, {"access_token": f"ya29.{self.issued}", "expires_in": 3600})
            assert body["code"] == "good-code"
            return _json(
                200,
                {
                    "access_token": f"ya29.{self.issued}",
                    "refresh_token": "1//refresh",
                    "expires_in": 3600,
                    "scope": "youtube.readonly yt-analytics.readonly",
                },
            )
        if url.path.endswith("/revoke"):
            self.revoked.append(
                dict(urllib.parse.parse_qsl((request.body or b"").decode()))["token"]
            )
            return HttpResponse(200, b"")
        if url.netloc == "api.monid.ai":
            self.monid_calls += 1
            return _json(
                200,
                {
                    "runId": "r",
                    "status": "COMPLETED",
                    "price": {"amount": {"value": 0}},
                    "output": {
                        "channelId": "UC1",
                        "videos": [
                            {
                                "id": s["id"],
                                "title": s["snippet"]["title"],
                                "views": int(s["statistics"]["viewCount"]) + 1,
                                "likes": 3,
                                "comments": 1,
                                "durationSeconds": int(s["contentDetails"]["duration"][2:-1]),
                                "postedAt": s["snippet"]["publishedAt"],
                            }
                            for s in self.shorts
                        ],
                    },
                },
            )
        assert request.headers["Authorization"].startswith("Bearer ya29.")
        if url.path.endswith("/channels"):
            return _json(
                200,
                {
                    "items": [
                        {
                            "id": "UC1",
                            "snippet": {"title": "Nikhil Makes"},
                            "contentDetails": {"relatedPlaylists": {"uploads": "UU1"}},
                        }
                    ]
                },
            )
        if url.path.endswith("/playlistItems"):
            return _json(
                200, {"items": [{"contentDetails": {"videoId": s["id"]}} for s in self.shorts]}
            )
        if url.path.endswith("/videos"):
            ids = q["id"].split(",")
            return _json(200, {"items": [s for s in self.shorts if s["id"] in ids]})
        if url.path.endswith("/reports"):
            vid = q["filters"].removeprefix("video==")
            return _json(
                200,
                {
                    "columnHeaders": [
                        {"name": "elapsedVideoTimeRatio"},
                        {"name": "audienceWatchRatio"},
                        {"name": "relativeRetentionPerformance"},
                    ],
                    "rows": self.curves.get(vid, []),
                },
            )
        return _json(404, {})


class Clock:
    def __init__(self) -> None:
        self.now = T0 + timedelta(days=20)

    def __call__(self) -> datetime:
        return self.now


def _config(**overrides: Any) -> LedgerConfig:
    base: dict[str, Any] = {
        "google_client_id": "cid",
        "google_client_secret": "secret",
        "redirect_uri": "http://127.0.0.1:3000/api/hl/v1/youtube/callback",
        "token_key": KEY,
        "monid_api_key": "monid_live_test",
    }
    base.update(overrides)
    return LedgerConfig(**base)


def _service(engine: Engine, fake: FakeGoogleAndMonid, clock: Clock, **cfg: Any) -> LedgerService:
    return LedgerService(engine, _config(**cfg), transport=fake, clock=clock)


def _user(engine: Engine) -> uuid.UUID:
    with engine.begin() as conn:
        return conn.execute(
            insert(users)
            .values(email=f"{uuid.uuid4().hex}@example.test", password_hash="x")  # noqa: S106 (not a real hash)
            .returning(users.c.id)
        ).scalar_one()


def _report(
    engine: Engine, ws: uuid.UUID, rank: float, created: datetime, duration: float = 30.0
) -> uuid.UUID:
    report = Report.model_validate(json.loads(BASE.read_text(encoding="utf-8")))
    score = ScoreResult(
        status="ok",
        tier="tier1",
        model_version="tier1-test",
        percentile=rank,
        interval_90=(max(0.0, rank - 30), min(100.0, rank + 30)),
        out_of_distribution=False,
        reason="",
    )
    video = report.timeline.video.model_copy(update={"duration_s": duration})
    timeline = report.timeline.model_copy(update={"video": video})
    report = report.model_copy(update={"score": score, "timeline": timeline})
    vid = make_video(engine, ws, uuid.uuid4().hex)
    job = Queue(engine).enqueue(ws, vid)
    with engine.begin() as conn:
        rid = repo.insert_report(conn, workspace_id=ws, video_id=vid, job_id=job, report=report)
        conn.execute(update(reports).where(reports.c.id == rid).values(created_at=created))
    return rid


def _connect(svc: LedgerService, user: uuid.UUID, ws: uuid.UUID) -> None:
    url = svc.start_connect(user, ws)
    state = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))["state"]
    svc.finish_connect(user, ws, state=state, code="good-code")


def test_status_says_what_is_missing(pg_engine: Engine) -> None:
    ws = make_workspace(pg_engine)
    fake, clock = FakeGoogleAndMonid(), Clock()
    bare = LedgerService(
        pg_engine,
        LedgerConfig(redirect_uri="http://x/cb"),
        transport=fake,
        clock=clock,
    )
    status = bare.status(ws)
    assert not status.google_ready
    assert "Google" in (status.google_reason or "")
    assert not status.monid_ready
    with pytest.raises(LedgerError, match="not set up"):
        bare.start_connect(_user(pg_engine), ws)
    no_key = _service(pg_engine, fake, clock, token_key=None)
    assert not no_key.status(ws).google_ready
    assert "token key" in (no_key.status(ws).google_reason or "")


def test_connecting_seals_tokens_and_state_is_single_use(pg_engine: Engine) -> None:
    ws, user = make_workspace(pg_engine), _user(pg_engine)
    fake, clock = FakeGoogleAndMonid(), Clock()
    svc = _service(pg_engine, fake, clock)
    url = svc.start_connect(user, ws)
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
    with pg_engine.connect() as conn:
        stored = conn.execute(select(oauth_states.c.state_hash)).scalar_one()
    assert q["state"] not in stored

    with pytest.raises(LedgerError, match="sign in"):
        svc.finish_connect(_user(pg_engine), ws, state=q["state"], code="good-code")
    url = svc.start_connect(user, ws)
    state = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))["state"]
    info = svc.finish_connect(user, ws, state=state, code="good-code")
    assert info.channel_title == "Nikhil Makes"
    with pytest.raises(LedgerError):
        svc.finish_connect(user, ws, state=state, code="good-code")  # used once

    with pg_engine.connect() as conn:
        row = conn.execute(select(youtube_connections)).one()
        dump = json.dumps({k: str(v) for k, v in row._mapping.items()})
    assert "1//refresh" not in dump
    assert "ya29" not in dump
    assert svc.status(ws).connection is not None


def test_an_expired_state_is_refused(pg_engine: Engine) -> None:
    ws, user = make_workspace(pg_engine), _user(pg_engine)
    fake, clock = FakeGoogleAndMonid(), Clock()
    svc = _service(pg_engine, fake, clock)
    url = svc.start_connect(user, ws)
    state = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))["state"]
    with pg_engine.begin() as conn:
        conn.execute(update(oauth_states).values(expires_at=text("now() - interval '1 minute'")))
    with pytest.raises(LedgerError, match="expired"):
        svc.finish_connect(user, ws, state=state, code="good-code")


def test_link_scores_a_short_posted_after_its_prediction(pg_engine: Engine) -> None:
    ws, user = make_workspace(pg_engine), _user(pg_engine)
    fake, clock = FakeGoogleAndMonid(), Clock()
    svc = _service(pg_engine, fake, clock)
    _connect(svc, user, ws)
    before = _report(pg_engine, ws, 70.0, T0, duration=20.4)
    fake.add_short("abc", T0 + timedelta(days=1), 20, views=900)
    fake.add_short("long", T0, 600, views=5)  # not a Short
    # 20 s Short: 5 s is elapsed ratio 0.25.
    fake.curves["abc"] = [[0.2, 0.8, 0.5], [0.3, 0.6, 0.55]]

    listing = svc.shorts(ws)
    assert listing.source == "youtube"
    assert [s.video_id for s in listing.shorts] == ["abc"]
    assert listing.shorts[0].suggested_reports == [before]

    entry = svc.link(ws, before, "abc")
    assert entry.pre_registered
    assert entry.retention_status == "ok"
    assert entry.watch_ratio_5s == pytest.approx(0.7)
    assert entry.relative_retention_5s == pytest.approx(0.525)
    assert entry.predicted_rank == 70.0
    assert (entry.views, entry.counts_source) == (900, "youtube")
    with pytest.raises(ValueError, match="already"):
        svc.link(ws, before, "abc")


def test_a_prediction_made_after_posting_is_not_pre_registered(pg_engine: Engine) -> None:
    ws, user = make_workspace(pg_engine), _user(pg_engine)
    fake, clock = FakeGoogleAndMonid(), Clock()
    svc = _service(pg_engine, fake, clock)
    _connect(svc, user, ws)
    fake.add_short("abc", T0, 20, views=10)
    after = _report(pg_engine, ws, 40.0, T0 + timedelta(days=2))
    entry = svc.link(ws, after, "abc")
    assert not entry.pre_registered
    assert entry.retention_status == "not_enough_views"  # the fake has no curve for it


def test_links_are_checked(pg_engine: Engine) -> None:
    ws, user = make_workspace(pg_engine), _user(pg_engine)
    fake, clock = FakeGoogleAndMonid(), Clock()
    svc = _service(pg_engine, fake, clock)
    _connect(svc, user, ws)
    fake.add_short("abc", T0 + timedelta(days=1), 20, views=10)
    other = _report(pg_engine, make_workspace(pg_engine), 50.0, T0)
    with pytest.raises(LookupError):
        svc.link(ws, other, "abc")
    mine = _report(pg_engine, ws, 50.0, T0)
    with pytest.raises(LookupError, match="channel"):
        svc.link(ws, mine, "not-on-my-channel")
    unscored = Report.model_validate(json.loads(BASE.read_text(encoding="utf-8")))
    vid = make_video(pg_engine, ws, uuid.uuid4().hex)
    with pg_engine.begin() as conn:
        rid = repo.insert_report(
            conn,
            workspace_id=ws,
            video_id=vid,
            job_id=Queue(pg_engine).enqueue(ws, vid),
            report=unscored,
        )
    with pytest.raises(ValueError, match="score"):
        svc.link(ws, rid, "abc")


def test_refresh_renews_an_expired_access_token(pg_engine: Engine) -> None:
    ws, user = make_workspace(pg_engine), _user(pg_engine)
    fake, clock = FakeGoogleAndMonid(), Clock()
    svc = _service(pg_engine, fake, clock)
    _connect(svc, user, ws)
    fake.add_short("abc", T0 + timedelta(days=1), 20, views=10)
    entry = svc.link(ws, _report(pg_engine, ws, 50.0, T0), "abc")
    assert entry.retention_status == "not_enough_views"
    fake.curves["abc"] = [[0.2, 0.9, 0.5], [0.3, 0.7, 0.5]]
    clock.now += timedelta(hours=2)  # the 1 hour access token has expired
    refreshed = svc.refresh(ws)
    assert fake.refreshes == 1
    assert refreshed[0].retention_status == "ok"
    assert refreshed[0].watch_ratio_5s == pytest.approx(0.8)


def test_disconnect_revokes_and_forgets(pg_engine: Engine) -> None:
    ws, user = make_workspace(pg_engine), _user(pg_engine)
    fake, clock = FakeGoogleAndMonid(), Clock()
    svc = _service(pg_engine, fake, clock)
    _connect(svc, user, ws)
    assert svc.disconnect(ws)
    assert fake.revoked == ["1//refresh"]
    with pg_engine.connect() as conn:
        assert conn.execute(select(youtube_connections)).first() is None
    assert not svc.disconnect(ws)


def test_deleting_a_user_revokes_every_connection_they_made(pg_engine: Engine) -> None:
    fake, clock = FakeGoogleAndMonid(), Clock()
    svc = _service(pg_engine, fake, clock)
    user = _user(pg_engine)
    for ws in (make_workspace(pg_engine), make_workspace(pg_engine)):
        _connect(svc, user, ws)
    assert svc.disconnect_user(user) == 2
    assert fake.revoked == ["1//refresh", "1//refresh"]
    assert svc.disconnect_user(user) == 0


def test_public_counts_come_from_monid_without_google(pg_engine: Engine) -> None:
    ws = make_workspace(pg_engine)
    fake, clock = FakeGoogleAndMonid(), Clock()
    svc = _service(pg_engine, fake, clock)
    with pytest.raises(ValueError, match="handle"):
        svc.set_handle(ws, "not a handle; DROP TABLE")
    svc.set_handle(ws, "@nikhil.makes")
    fake.add_short("abc", T0 + timedelta(days=1), 20, views=10)
    listing = svc.shorts(ws)
    assert listing.source == "monid"
    assert listing.shorts[0].views == 11
    entry = svc.link(ws, _report(pg_engine, ws, 50.0, T0), "abc")
    assert entry.retention_status == "not_connected"
    assert entry.watch_ratio_5s is None
    assert (entry.views, entry.likes, entry.counts_source) == (11, 3, "monid")


def test_calibration_needs_five_and_then_reports_spearman(pg_engine: Engine) -> None:
    ws, user = make_workspace(pg_engine), _user(pg_engine)
    fake, clock = FakeGoogleAndMonid(), Clock()
    svc = _service(pg_engine, fake, clock)
    _connect(svc, user, ws)
    for i, rank in enumerate((20.0, 35.0, 50.0, 65.0, 80.0, 90.0)):
        vid = f"s{i}"
        fake.add_short(vid, T0 + timedelta(days=1 + i), 20, views=100 * (i + 1))
        ratio = 0.3 + i * 0.1
        fake.curves[vid] = [[0.2, ratio, 0.5], [0.3, ratio, 0.5]]
        svc.link(ws, _report(pg_engine, ws, rank, T0), vid)
        if i == 3:
            early = svc.calibration(ws, resamples=200)
            assert early.retention.status == "not_enough"
            assert early.retention.n == 4
    result = svc.calibration(ws, resamples=200)
    assert result.retention.status == "ok"
    assert result.retention.n == 6
    assert result.retention.rho == pytest.approx(1.0)
    assert result.views.n == 6
    assert result.half_width is not None
    assert result.posts_for_0_2 > 6
    with pg_engine.connect() as conn:
        assert conn.execute(select(ledger_entries.c.id)).all()
