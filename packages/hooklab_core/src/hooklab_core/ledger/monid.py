"""Public channel counts from monid.ai's free endpoint (F6, ADR 0015).

Only ``sft /free/youtube/channel-videos`` is called: $0 a call (checked 2026-12-12), the
channel's latest 10 videos with public views, likes and comments. A run that reports any price
is refused, so this client can never spend money. Used only for the creator's own channel.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from hooklab_core.ledger.google import parse_time
from hooklab_core.ledger.http import HttpError, Request, Transport

PROVIDER: Final = "sft"
ENDPOINT: Final = "/free/youtube/channel-videos"
_POLLS: Final = 20


class MonidError(RuntimeError):
    """monid could not give the counts. Never carries the API key."""


@dataclass(frozen=True, slots=True)
class PublicVideo:
    video_id: str
    title: str
    views: int | None
    likes: int | None
    comments: int | None
    duration_s: float | None
    posted_at: datetime | None


def _int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


class MonidClient:
    def __init__(
        self,
        api_key: str,
        transport: Transport,
        *,
        base_url: str = "https://api.monid.ai",
        poll_s: float = 1.0,
    ) -> None:
        self._key = api_key
        self._transport = transport
        self._base = base_url.rstrip("/")
        self._poll_s = poll_s

    def _send(self, method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, Any]:
        headers = {"Authorization": f"Bearer {self._key}", "Content-Type": "application/json"}
        data = json.dumps(body).encode() if body is not None else None
        try:
            response = self._transport(Request(method, f"{self._base}{path}", headers, data))
            return response.status, response.json()
        except HttpError as exc:
            raise MonidError(f"monid: {exc}") from exc

    def channel_videos(self, channel: str) -> tuple[str | None, list[PublicVideo]]:
        status, run = self._send(
            "POST",
            "/v1/run",
            {
                "provider": PROVIDER,
                "endpoint": ENDPOINT,
                "input": {"channel": channel, "limit": 10},
            },
        )
        polls = 0
        while status == 202 or (
            isinstance(run, dict) and run.get("status") in {"READY", "RUNNING"}
        ):
            if polls >= _POLLS or not isinstance(run, dict) or not run.get("runId"):
                raise MonidError("monid did not finish in time.")
            polls += 1
            time.sleep(self._poll_s)
            status, run = self._send("GET", f"/v1/runs/{run['runId']}")
        if status >= 400 or not isinstance(run, dict):
            raise MonidError(f"monid answered HTTP {status}.")
        if run.get("status") != "COMPLETED":
            raise MonidError(f"monid run ended {run.get('status')}.")
        price = (run.get("price") or {}).get("amount") or {}
        if price.get("value") not in (None, 0):
            raise MonidError("monid charged for a run that should be free; stopped.")
        output = run.get("output") or {}
        videos = [
            PublicVideo(
                str(v["id"]),
                str(v.get("title") or ""),
                _int(v.get("views")),
                _int(v.get("likes")),
                _int(v.get("comments")),
                float(v["durationSeconds"])
                if isinstance(v.get("durationSeconds"), int | float)
                else None,
                parse_time(v["postedAt"]) if isinstance(v.get("postedAt"), str) else None,
            )
            for v in output.get("videos") or []
            if isinstance(v, dict) and v.get("id")
        ]
        channel_id = output.get("channelId")
        return (str(channel_id) if channel_id else None), videos
