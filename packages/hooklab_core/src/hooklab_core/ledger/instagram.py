"""Instagram Reels for the Prediction Ledger (research idea, M12): the creator's own Reels and
their skip rate, through the Instagram API with the creator's OAuth consent.

``reels_skip_rate`` (checked on Meta's docs 2026-12-13, added 2025-12-03, marked "estimated and in
development") is the share of initial views skipped within the first **3** seconds. Hook Lab
predicts the share still watching past **5** seconds, so the two are never put on one scale or
mixed into one calibration: a Reel's number is reported as "held past 3 s", labelled as such.

TODO(blocked): there is no Meta app, so no app review, no Instagram Login and no access token.
The client below runs only against fakes shaped like Meta's documented responses. Before it is
wired into the Ledger: create the app, pin the Graph API version in ``docs/VERSIONS.md``, confirm
the bearer header against a real token, and add the OAuth flow next to the Google one.
"""

from __future__ import annotations

import math
import re
import urllib.parse
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from hooklab_core.ledger.http import HttpError, Request, Transport

SKIP_WINDOW_S: Final = 3.0
METRIC: Final = "reels_skip_rate"
MAX_REELS: Final = 50
_SAFE_ID = re.compile(r"^[0-9A-Za-z_]{1,64}$")


class InstagramError(RuntimeError):
    """The Instagram API refused or could not answer. Never carries the access token."""


@dataclass(frozen=True, slots=True)
class InstagramConfig:
    base_url: str | None
    """The versioned Graph API base, such as ``https://graph.instagram.com/vNN.0``. None until a
    Meta app exists (TODO(blocked))."""

    @property
    def ready(self) -> bool:
        return bool(self.base_url)


@dataclass(frozen=True, slots=True)
class Reel:
    media_id: str
    posted_at: datetime | None
    caption: str
    permalink: str | None


@dataclass(frozen=True, slots=True)
class SkipRate:
    media_id: str
    skip_rate: float
    """Share of initial views skipped in the first 3 s, 0 to 1."""
    window_s: float = SKIP_WINDOW_S

    @property
    def held_past_3s(self) -> float:
        return 1.0 - self.skip_rate


def _time(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%S%z")
    except ValueError:
        return None


def _number(item: dict[str, Any]) -> float | None:
    """The metric value, from ``values[0].value`` or ``total_value.value``."""
    raw: Any = None
    values = item.get("values")
    if isinstance(values, list) and values and isinstance(values[0], dict):
        raw = values[0].get("value")
    total = item.get("total_value")
    if raw is None and isinstance(total, dict):
        raw = total.get("value")
    if isinstance(raw, bool) or not isinstance(raw, int | float) or not math.isfinite(raw):
        return None
    return float(raw)


class InstagramClient:
    def __init__(self, base_url: str, transport: Transport) -> None:
        self._base = base_url.rstrip("/")
        self._transport = transport

    def _get(self, token: str, path: str, params: dict[str, str]) -> Any:
        url = f"{self._base}/{path}?{urllib.parse.urlencode(params)}"
        try:
            response = self._transport(
                Request("GET", url, headers={"Authorization": f"Bearer {token}"})
            )
            body = response.json()
        except HttpError as exc:
            raise InstagramError(f"Instagram could not be reached: {exc}") from None
        if response.status != 200:
            error = body.get("error") if isinstance(body, dict) else None
            code = error.get("code") if isinstance(error, dict) else None
            raise InstagramError(
                f"Instagram refused the request (HTTP {response.status}, code {code})."
            )
        return body

    def reels(self, token: str, user_id: str) -> list[Reel]:
        """The creator's own most recent Reels (feed posts and stories are left out)."""
        if not _SAFE_ID.match(user_id):
            raise InstagramError("That is not an Instagram user id.")
        body = self._get(
            token,
            f"{user_id}/media",
            {
                "fields": "id,media_product_type,timestamp,caption,permalink",
                "limit": str(MAX_REELS),
            },
        )
        items = body.get("data") if isinstance(body, dict) else None
        out: list[Reel] = []
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict) or item.get("media_product_type") != "REELS":
                continue
            media_id = item.get("id")
            if not isinstance(media_id, str) or not _SAFE_ID.match(media_id):
                continue
            caption = item.get("caption")
            permalink = item.get("permalink")
            out.append(
                Reel(
                    media_id=media_id,
                    posted_at=_time(item.get("timestamp")),
                    caption=caption[:200] if isinstance(caption, str) else "",
                    permalink=permalink if isinstance(permalink, str) else None,
                )
            )
        return out

    def skip_rate(self, token: str, media_id: str) -> SkipRate | None:
        """The Reel's 3 second skip rate, or None when Instagram has no usable number for it."""
        if not _SAFE_ID.match(media_id):
            raise InstagramError("That is not an Instagram media id.")
        body = self._get(token, f"{media_id}/insights", {"metric": METRIC})
        items = body.get("data") if isinstance(body, dict) else None
        for item in items if isinstance(items, list) else []:
            if isinstance(item, dict) and item.get("name") == METRIC:
                value = _number(item)
                if value is None or not 0.0 <= value <= 100.0:
                    return None
                return SkipRate(media_id=media_id, skip_rate=value / 100.0)
        return None
