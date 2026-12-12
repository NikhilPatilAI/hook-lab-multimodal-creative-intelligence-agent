"""Google sign in and the YouTube Data and Analytics APIs (F6), read-only scopes only.

Checked 2026-12-12 against Google's docs: the authorization code flow with PKCE
(``accounts.google.com/o/oauth2/v2/auth``, ``oauth2.googleapis.com/token``), YouTube Data API
v3 (``channels``, ``playlistItems``, ``videos``) and YouTube Analytics API v2 ``reports``
with dimension ``elapsedVideoTimeRatio`` and a single ``video==ID`` filter.
"""

from __future__ import annotations

import base64
import hashlib
import re
import secrets
import urllib.parse
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any, Final

from hooklab_core.ledger.http import HttpError, Request, Transport, form

SCOPES: Final = (
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
)
SHORTS_MAX_S: Final = 180.0
_ISO_DURATION = re.compile(
    r"^P(?:(?P<d>\d+)D)?(?:T(?:(?P<h>\d+)H)?(?:(?P<m>\d+)M)?(?:(?P<s>\d+(?:\.\d+)?)S)?)?$"
)


class GoogleError(RuntimeError):
    """Google answered with an error, or could not be reached. Never carries token values."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True, slots=True)
class GoogleConfig:
    client_id: str
    client_secret: str
    redirect_uri: str
    auth_url: str = "https://accounts.google.com/o/oauth2/v2/auth"
    token_url: str = "https://oauth2.googleapis.com/token"  # noqa: S105
    revoke_url: str = "https://oauth2.googleapis.com/revoke"
    data_url: str = "https://www.googleapis.com/youtube/v3"
    analytics_url: str = "https://youtubeanalytics.googleapis.com/v2"


@dataclass(frozen=True, slots=True)
class Tokens:
    access_token: str
    refresh_token: str | None
    expires_in: int
    scope: str


@dataclass(frozen=True, slots=True)
class Channel:
    channel_id: str
    title: str
    uploads: str


@dataclass(frozen=True, slots=True)
class YtVideo:
    video_id: str
    title: str
    published_at: datetime
    duration_s: float
    views: int | None
    likes: int | None
    comments: int | None


def pkce_pair() -> tuple[str, str]:
    """(verifier, S256 challenge) per RFC 7636."""
    verifier = secrets.token_urlsafe(64)[:96]
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return verifier, base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def iso_duration_s(text: str) -> float | None:
    match = _ISO_DURATION.match(text or "")
    if match is None:
        return None
    parts = {k: float(v) if v else 0.0 for k, v in match.groupdict().items()}
    return parts["d"] * 86400 + parts["h"] * 3600 + parts["m"] * 60 + parts["s"]


def parse_time(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(UTC)


def _int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


class GoogleClient:
    def __init__(self, config: GoogleConfig, transport: Transport) -> None:
        self.config = config
        self._transport = transport

    # Sign in.

    def authorize_url(self, *, state: str, code_challenge: str) -> str:
        query = {
            "client_id": self.config.client_id,
            "redirect_uri": self.config.redirect_uri,
            "response_type": "code",
            "scope": " ".join(SCOPES),
            "access_type": "offline",
            "prompt": "consent",
            "include_granted_scopes": "true",
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        return f"{self.config.auth_url}?{urllib.parse.urlencode(query)}"

    def _token(self, fields: Mapping[str, str]) -> Tokens:
        body = {
            "client_id": self.config.client_id,
            "client_secret": self.config.client_secret,
            **fields,
        }
        data = self._call(
            Request(
                "POST",
                self.config.token_url,
                {"Content-Type": "application/x-www-form-urlencoded"},
                form(body),
            ),
            "Google sign in",
        )
        access = data.get("access_token")
        if not isinstance(access, str) or not access:
            raise GoogleError("Google sent no access token.")
        refresh = data.get("refresh_token")
        return Tokens(
            access,
            refresh if isinstance(refresh, str) and refresh else None,
            int(data.get("expires_in") or 0),
            str(data.get("scope") or ""),
        )

    def exchange(self, *, code: str, verifier: str) -> Tokens:
        tokens = self._token(
            {
                "grant_type": "authorization_code",
                "code": code,
                "code_verifier": verifier,
                "redirect_uri": self.config.redirect_uri,
            }
        )
        if tokens.refresh_token is None:
            raise GoogleError("Google sent no refresh token; remove Hook Lab's access and retry.")
        return tokens

    def refresh(self, refresh_token: str) -> Tokens:
        return self._token({"grant_type": "refresh_token", "refresh_token": refresh_token})

    def revoke(self, token: str) -> None:
        self._call(
            Request(
                "POST",
                self.config.revoke_url,
                {"Content-Type": "application/x-www-form-urlencoded"},
                form({"token": token}),
            ),
            "Google revoke",
            allow_empty=True,
        )

    # YouTube.

    def _get(self, base: str, path: str, access: str, query: Mapping[str, str]) -> Any:
        url = f"{base}/{path}?{urllib.parse.urlencode(query)}"
        return self._call(
            Request("GET", url, {"Authorization": f"Bearer {access}"}), f"YouTube {path}"
        )

    def my_channel(self, access: str) -> Channel:
        data = self._get(
            self.config.data_url,
            "channels",
            access,
            {"part": "snippet,contentDetails", "mine": "true"},
        )
        items = data.get("items") or []
        if not items:
            raise GoogleError("This Google account has no YouTube channel.")
        item = items[0]
        uploads = item.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
        return Channel(str(item["id"]), str(item.get("snippet", {}).get("title", "")), uploads)

    def recent_shorts(self, access: str, uploads: str, *, limit: int = 50) -> list[YtVideo]:
        listing = self._get(
            self.config.data_url,
            "playlistItems",
            access,
            {"part": "contentDetails", "playlistId": uploads, "maxResults": str(min(limit, 50))},
        )
        ids = [
            str(i["contentDetails"]["videoId"])
            for i in listing.get("items") or []
            if i.get("contentDetails", {}).get("videoId")
        ]
        if not ids:
            return []
        data = self._get(
            self.config.data_url,
            "videos",
            access,
            {"part": "snippet,contentDetails,statistics", "id": ",".join(ids)},
        )
        out: list[YtVideo] = []
        for item in data.get("items") or []:
            duration = iso_duration_s(item.get("contentDetails", {}).get("duration", ""))
            if duration is None or duration <= 0 or duration > SHORTS_MAX_S:
                continue
            snippet = item.get("snippet", {})
            stats = item.get("statistics", {})
            out.append(
                YtVideo(
                    str(item["id"]),
                    str(snippet.get("title", "")),
                    parse_time(str(snippet["publishedAt"])),
                    duration,
                    _int(stats.get("viewCount")),
                    _int(stats.get("likeCount")),
                    _int(stats.get("commentCount")),
                )
            )
        return out

    def retention(
        self, access: str, video_id: str, *, start: date, end: date
    ) -> list[tuple[float, float, float | None]]:
        data = self._get(
            self.config.analytics_url,
            "reports",
            access,
            {
                "ids": "channel==MINE",
                "startDate": start.isoformat(),
                "endDate": end.isoformat(),
                "dimensions": "elapsedVideoTimeRatio",
                "metrics": "audienceWatchRatio,relativeRetentionPerformance",
                "filters": f"video=={video_id}",
            },
        )
        names = [h.get("name") for h in data.get("columnHeaders") or []]
        try:
            x, y = names.index("elapsedVideoTimeRatio"), names.index("audienceWatchRatio")
        except ValueError:
            return []
        rel = (
            names.index("relativeRetentionPerformance")
            if "relativeRetentionPerformance" in names
            else None
        )
        rows: Sequence[Sequence[Any]] = data.get("rows") or []
        return [
            (float(r[x]), float(r[y]), float(r[rel]) if rel is not None else None) for r in rows
        ]

    def _call(self, request: Request, what: str, *, allow_empty: bool = False) -> Any:
        try:
            response = self._transport(request)
        except HttpError as exc:
            raise GoogleError(f"{what}: {exc}") from exc
        if response.status >= 400:
            raise GoogleError(f"{what} failed (HTTP {response.status}).", response.status)
        if allow_empty and not response.body:
            return {}
        try:
            data = response.json()
        except HttpError as exc:
            raise GoogleError(f"{what}: the answer was not JSON.") from exc
        if not isinstance(data, dict):
            raise GoogleError(f"{what}: unexpected answer.")
        return data
