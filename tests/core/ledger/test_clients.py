"""Google (OAuth, YouTube Data, YouTube Analytics) and monid clients against a fake transport."""

from __future__ import annotations

import json
import urllib.parse
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any

import pytest

from hooklab_core.ledger.google import (
    SCOPES,
    GoogleClient,
    GoogleConfig,
    GoogleError,
    iso_duration_s,
    pkce_pair,
)
from hooklab_core.ledger.http import HttpError, HttpResponse, Request
from hooklab_core.ledger.monid import MonidClient, MonidError

Handler = Callable[[Request], HttpResponse]


def _json(status: int, body: Any) -> HttpResponse:
    return HttpResponse(status, json.dumps(body).encode())


class FakeTransport:
    def __init__(self, handler: Handler) -> None:
        self.handler = handler
        self.requests: list[Request] = []

    def __call__(self, request: Request) -> HttpResponse:
        self.requests.append(request)
        return self.handler(request)


CONFIG = GoogleConfig(
    client_id="client-123",
    client_secret="secret-456",  # noqa: S106
    redirect_uri="https://app.example/api/hl/v1/youtube/callback",
)


def _query(url: str) -> dict[str, str]:
    return dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))


def test_authorize_url_asks_only_for_read_scopes_with_pkce_and_state() -> None:
    verifier, challenge = pkce_pair()
    assert 43 <= len(verifier) <= 128
    url = GoogleClient(CONFIG, FakeTransport(lambda r: _json(500, {}))).authorize_url(
        state="st", code_challenge=challenge
    )
    q = _query(url)
    assert url.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    assert q["scope"] == " ".join(SCOPES)
    assert all(s.endswith("readonly") for s in SCOPES)
    assert q["code_challenge_method"] == "S256"
    assert q["code_challenge"] == challenge
    assert q["state"] == "st"
    assert q["access_type"] == "offline"
    assert q["redirect_uri"] == CONFIG.redirect_uri


def test_exchange_posts_the_code_and_verifier() -> None:
    fake = FakeTransport(
        lambda r: _json(
            200,
            {"access_token": "ya29", "refresh_token": "1//r", "expires_in": 3599, "scope": "x"},
        )
    )
    tokens = GoogleClient(CONFIG, fake).exchange(code="c0de", verifier="v" * 50)
    assert (tokens.access_token, tokens.refresh_token, tokens.expires_in) == ("ya29", "1//r", 3599)
    sent = dict(urllib.parse.parse_qsl(fake.requests[0].body.decode()))  # type: ignore[union-attr]
    assert sent["grant_type"] == "authorization_code"
    assert sent["code_verifier"] == "v" * 50
    assert sent["client_secret"] == "secret-456"  # noqa: S105


def test_exchange_without_a_refresh_token_is_an_error() -> None:
    fake = FakeTransport(lambda r: _json(200, {"access_token": "ya29", "expires_in": 3599}))
    with pytest.raises(GoogleError, match="refresh token"):
        GoogleClient(CONFIG, fake).exchange(code="c", verifier="v" * 50)


def test_google_errors_carry_the_status_not_the_body_secrets() -> None:
    fake = FakeTransport(lambda r: _json(400, {"error": "invalid_grant"}))
    with pytest.raises(GoogleError) as info:
        GoogleClient(CONFIG, fake).refresh("1//r")
    assert info.value.status == 400
    assert "1//r" not in str(info.value)


def test_iso_durations() -> None:
    assert iso_duration_s("PT59S") == 59.0
    assert iso_duration_s("PT1M2S") == 62.0
    assert iso_duration_s("PT1H") == 3600.0
    assert iso_duration_s("P0D") == 0.0
    assert iso_duration_s("garbage") is None


def _youtube(request: Request) -> HttpResponse:
    path = urllib.parse.urlsplit(request.url).path
    q = _query(request.url)
    assert request.headers["Authorization"] == "Bearer ya29"
    if path.endswith("/channels"):
        assert q["mine"] == "true"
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
    if path.endswith("/playlistItems"):
        assert q["playlistId"] == "UU1"
        return _json(200, {"items": [{"contentDetails": {"videoId": v}} for v in ("a", "b")]})
    if path.endswith("/videos"):
        assert q["id"] == "a,b"
        return _json(
            200,
            {
                "items": [
                    {
                        "id": "a",
                        "snippet": {"title": "Short A", "publishedAt": "2026-12-10T10:00:00Z"},
                        "contentDetails": {"duration": "PT31S"},
                        "statistics": {"viewCount": "1200", "likeCount": "80"},
                    },
                    {
                        "id": "b",
                        "snippet": {"title": "Long B", "publishedAt": "2026-12-09T10:00:00Z"},
                        "contentDetails": {"duration": "PT12M"},
                        "statistics": {"viewCount": "5"},
                    },
                ]
            },
        )
    if path.endswith("/reports"):
        assert q["ids"] == "channel==MINE"
        assert q["dimensions"] == "elapsedVideoTimeRatio"
        assert q["metrics"] == "audienceWatchRatio,relativeRetentionPerformance"
        assert q["filters"] == "video==a"
        return _json(
            200,
            {
                "columnHeaders": [
                    {"name": "elapsedVideoTimeRatio"},
                    {"name": "audienceWatchRatio"},
                    {"name": "relativeRetentionPerformance"},
                ],
                "rows": [[0.1, 1.1, 0.6], [0.2, 0.9, 0.55]],
            },
        )
    return _json(404, {})


def test_channel_shorts_and_retention() -> None:
    client = GoogleClient(CONFIG, FakeTransport(_youtube))
    channel = client.my_channel("ya29")
    assert (channel.channel_id, channel.title, channel.uploads) == ("UC1", "Nikhil Makes", "UU1")
    shorts = client.recent_shorts("ya29", "UU1")
    assert [s.video_id for s in shorts] == ["a"]  # the 12 minute video is not a Short
    a = shorts[0]
    assert a.duration_s == 31.0
    assert a.views == 1200
    assert a.likes == 80
    assert a.comments is None
    assert a.published_at == datetime(2026, 12, 10, 10, tzinfo=UTC)
    rows = client.retention("ya29", "a", start=date(2026, 12, 10), end=date(2026, 12, 12))
    assert rows == [(0.1, 1.1, 0.6), (0.2, 0.9, 0.55)]


def test_monid_runs_the_free_endpoint_synchronously() -> None:
    def handler(request: Request) -> HttpResponse:
        assert request.url == "https://api.monid.ai/v1/run"
        assert request.headers["Authorization"] == "Bearer monid_test_key"
        body = json.loads(request.body or b"{}")
        assert body["provider"] == "sft"
        assert body["endpoint"] == "/free/youtube/channel-videos"
        assert body["input"] == {"channel": "@nikhil", "limit": 10}
        return _json(
            200,
            {
                "runId": "r1",
                "status": "COMPLETED",
                "output": {
                    "channelId": "UC1",
                    "videos": [
                        {
                            "id": "a",
                            "title": "Short A",
                            "views": 1300,
                            "likes": 81,
                            "comments": 4,
                            "durationSeconds": 31,
                            "postedAt": "2026-12-10T10:00:00.000Z",
                        }
                    ],
                },
                "providerResponse": {"httpStatus": 200},
                "price": {"amount": {"value": 0, "currency": "USD"}},
            },
        )

    client = MonidClient("monid_test_key", FakeTransport(handler))
    channel_id, videos = client.channel_videos("@nikhil")
    assert channel_id == "UC1"
    assert videos[0].video_id == "a"
    assert (videos[0].views, videos[0].likes, videos[0].comments) == (1300, 81, 4)
    assert videos[0].duration_s == 31.0


def test_monid_polls_an_asynchronous_run() -> None:
    calls: list[str] = []

    def handler(request: Request) -> HttpResponse:
        calls.append(f"{request.method} {request.url}")
        if request.method == "POST":
            return _json(202, {"runId": "r9", "status": "RUNNING"})
        if len(calls) < 3:
            return _json(200, {"runId": "r9", "status": "RUNNING"})
        return _json(200, {"runId": "r9", "status": "COMPLETED", "output": {"videos": []}})

    client = MonidClient("k", FakeTransport(handler), poll_s=0.0)
    assert client.channel_videos("@x") == (None, [])
    assert calls[1] == "GET https://api.monid.ai/v1/runs/r9"


@pytest.mark.parametrize(
    ("status", "body", "match"),
    [
        (200, {"status": "BLOCKED", "runId": "r"}, "BLOCKED"),
        (404, {"code": "not_found", "message": "unknown channel"}, "404"),
        (200, {"status": "COMPLETED", "output": {}, "price": {"amount": {"value": 3}}}, "free"),
    ],
)
def test_monid_failures_are_errors(status: int, body: dict[str, Any], match: str) -> None:
    client = MonidClient("k", FakeTransport(lambda r: _json(status, body)))
    with pytest.raises(MonidError, match=match):
        client.channel_videos("@x")


def test_transport_rejects_non_https_urls() -> None:
    from hooklab_core.ledger.http import urllib_transport

    with pytest.raises(HttpError, match="https"):
        urllib_transport(Request("GET", "file:///etc/passwd", {}))
