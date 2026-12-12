"""A small HTTP layer for the Ledger's outside calls (Google, monid).

Clients take a ``Transport`` so tests run against fakes. The real one uses ``urllib`` with a
timeout, speaks only https (plain http only to the loopback address, for a local fake), and
never follows a redirect to another scheme.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Final

TIMEOUT_S: Final = 15.0
MAX_BODY: Final = 5 * 1024 * 1024
_LOOPBACK: Final = frozenset({"127.0.0.1", "::1", "localhost"})


class HttpError(RuntimeError):
    """The request could not be made or answered (network, scheme, size)."""


@dataclass(frozen=True, slots=True)
class Request:
    method: str
    url: str
    headers: Mapping[str, str] = field(default_factory=dict)
    body: bytes | None = None
    timeout_s: float = TIMEOUT_S


@dataclass(frozen=True, slots=True)
class HttpResponse:
    status: int
    body: bytes

    def json(self) -> Any:
        try:
            return json.loads(self.body or b"null")
        except ValueError as exc:
            raise HttpError("The answer was not JSON.") from exc


Transport = Callable[[Request], HttpResponse]


def check_url(url: str) -> None:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme == "https" and parts.hostname:
        return
    if parts.scheme == "http" and parts.hostname in _LOOPBACK:
        return
    raise HttpError("Only https URLs are allowed.")


def urllib_transport(request: Request) -> HttpResponse:
    check_url(request.url)
    raw = urllib.request.Request(  # noqa: S310 (scheme checked above)
        request.url, data=request.body, headers=dict(request.headers), method=request.method
    )
    try:
        with urllib.request.urlopen(raw, timeout=request.timeout_s) as response:  # noqa: S310
            check_url(response.geturl())
            return HttpResponse(response.status, response.read(MAX_BODY + 1)[:MAX_BODY])
    except urllib.error.HTTPError as exc:
        return HttpResponse(exc.code, exc.read(MAX_BODY))
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise HttpError(f"Could not reach {urllib.parse.urlsplit(request.url).hostname}.") from exc


def form(fields: Mapping[str, str]) -> bytes:
    return urllib.parse.urlencode(fields).encode()
