"""Instagram Reels for the Prediction Ledger (research idea, M12), against a fake Graph API.

TODO(blocked): no Meta app exists, so this runs only against recorded shapes from Meta's docs."""

from __future__ import annotations

import json

import pytest

from hooklab_core.ledger.http import HttpResponse, Request
from hooklab_core.ledger.instagram import (
    SKIP_WINDOW_S,
    InstagramClient,
    InstagramConfig,
    InstagramError,
)

BASE = "https://graph.example.test/v0"


def _fake(routes: dict[str, tuple[int, object]], seen: list[Request]):  # type: ignore[no-untyped-def]
    def transport(request: Request) -> HttpResponse:
        seen.append(request)
        for prefix, (status, body) in routes.items():
            if request.url.startswith(prefix):
                return HttpResponse(status, json.dumps(body).encode())
        return HttpResponse(404, b"{}")

    return transport


def test_without_a_meta_app_the_reels_ledger_is_not_ready() -> None:
    assert not InstagramConfig(base_url=None).ready
    assert InstagramConfig(base_url=BASE).ready


def test_only_reels_are_listed_and_the_token_never_enters_the_url() -> None:
    seen: list[Request] = []
    media = {
        "data": [
            {"id": "1", "media_product_type": "REELS", "timestamp": "2026-12-01T10:00:00+0000",
             "caption": "Cake explodes", "permalink": "https://www.instagram.com/reel/abc/"},
            {"id": "2", "media_product_type": "FEED", "timestamp": "2026-12-02T10:00:00+0000"},
        ]
    }  # fmt: skip
    client = InstagramClient(BASE, _fake({f"{BASE}/17841/media": (200, media)}, seen))
    reels = client.reels("secret-token", "17841")
    assert [r.media_id for r in reels] == ["1"]
    assert reels[0].caption == "Cake explodes"
    assert reels[0].posted_at is not None
    assert "secret-token" not in seen[0].url
    assert seen[0].headers["Authorization"] == "Bearer secret-token"


@pytest.mark.parametrize(
    "item",
    [
        {"name": "reels_skip_rate", "period": "lifetime", "values": [{"value": 37.5}]},
        {"name": "reels_skip_rate", "total_value": {"value": 37.5}},
    ],
)
def test_skip_rate_is_a_three_second_quantity(item: dict[str, object]) -> None:
    client = InstagramClient(BASE, _fake({f"{BASE}/1/insights": (200, {"data": [item]})}, []))
    rate = client.skip_rate("t", "1")
    assert rate is not None
    assert rate.skip_rate == pytest.approx(0.375)
    assert rate.held_past_3s == pytest.approx(0.625)
    assert rate.window_s == SKIP_WINDOW_S == 3.0


def test_a_missing_or_impossible_skip_rate_is_none() -> None:
    for body in ({"data": []}, {"data": [{"name": "reels_skip_rate", "values": [{"value": 140}]}]}):
        client = InstagramClient(BASE, _fake({f"{BASE}/1/insights": (200, body)}, []))
        assert client.skip_rate("t", "1") is None


def test_an_api_error_never_carries_the_token() -> None:
    error = {"error": {"message": "Invalid OAuth access token secret-token", "code": 190}}
    client = InstagramClient(BASE, _fake({f"{BASE}/1/insights": (400, error)}, []))
    with pytest.raises(InstagramError) as info:
        client.skip_rate("secret-token", "1")
    assert "secret-token" not in str(info.value)
    assert "190" in str(info.value)
