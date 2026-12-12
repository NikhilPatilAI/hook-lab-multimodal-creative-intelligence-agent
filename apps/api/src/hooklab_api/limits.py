"""Rate limits for the API: who is asking (IP, email, workspace) and the 429 answer."""

from __future__ import annotations

import ipaddress
from collections.abc import Sequence
from typing import Literal

from fastapi import HTTPException, Request, status
from fastapi.concurrency import run_in_threadpool

from hooklab_api.state import Db
from hooklab_core.billing.quota import QuotaExceeded
from hooklab_core.config import Settings
from hooklab_core.ratelimit import Limit, hit

Name = Literal[
    "signup_ip",
    "login_ip",
    "login_email",
    "upload",
    "agent",
    "api_keys",
    "surgeon",
    "script",
    "voices",
    "share_public",
    "account",
    "arena_public",
    "ledger",
]


def limits(settings: Settings) -> dict[Name, Limit]:
    return {
        "signup_ip": Limit("signup_ip", settings.rate_signup_per_ip_hour, 3600),
        "login_ip": Limit("login_ip", settings.rate_login_per_ip_15min, 900),
        "login_email": Limit("login_email", settings.rate_login_per_email_15min, 900),
        "upload": Limit("upload", settings.rate_upload_per_workspace_hour, 3600),
        "agent": Limit("agent", settings.rate_agent_per_workspace_hour, 3600),
        "api_keys": Limit("api_keys", settings.rate_api_keys_per_workspace_day, 86400),
        "surgeon": Limit("surgeon", settings.rate_surgeon_per_workspace_hour, 3600),
        "script": Limit("script", settings.rate_script_per_workspace_hour, 3600),
        "voices": Limit("voices", settings.rate_voices_per_workspace_day, 86400),
        "share_public": Limit("share_public", settings.rate_share_per_ip_minute, 60),
        "account": Limit("account", settings.rate_account_per_workspace_day, 86400),
        "arena_public": Limit("arena_public", settings.rate_arena_votes_per_ip_minute, 60),
        "ledger": Limit("ledger", settings.rate_ledger_per_workspace_hour, 3600),
    }


def _ip(value: str) -> str | None:
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError:
        return None


def _networks(trusted: Sequence[str]) -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    """Trusted proxies as networks: an address is a /32 or /128; a malformed entry is dropped."""
    out: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = []
    for entry in trusted:
        try:
            out.append(ipaddress.ip_network(entry.strip(), strict=False))
        except ValueError:
            continue
    return out


def _trusted(ip: str, networks: Sequence[ipaddress.IPv4Network | ipaddress.IPv6Network]) -> bool:
    addr = ipaddress.ip_address(ip)
    return any(addr.version == net.version and addr in net for net in networks)


def client_ip(peer: str | None, forwarded_for: str | None, trusted: Sequence[str]) -> str:
    """The caller's IP. ``X-Forwarded-For`` is read only when the direct peer is a trusted proxy
    (an address or a subnet such as the Container Apps infrastructure subnet), from the right,
    skipping trusted hops, so a client cannot choose its own IP."""
    if peer is None:
        return "unknown"
    networks = _networks(trusted)
    peer_ip = _ip(peer)
    if peer_ip is None or not _trusted(peer_ip, networks) or not forwarded_for:
        return peer
    for raw in reversed(forwarded_for.split(",")):
        ip = _ip(raw)
        if ip is None:
            return peer
        if not _trusted(ip, networks):
            return ip
    return peer


def request_ip(request: Request, settings: Settings) -> str:
    peer = request.client.host if request.client else None
    return client_ip(peer, request.headers.get("x-forwarded-for"), settings.trusted_proxies)


async def enforce(db: Db, name: Name, key: str) -> None:
    """Count the request; raise 429 with ``Retry-After`` once the limit is used up."""
    decision = await run_in_threadpool(hit, db.engine, limits(db.settings)[name], key)
    if not decision.allowed:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many requests. Wait a little and try again.",
            headers={"Retry-After": str(decision.retry_after_s)},
        )


def quota_refused(exc: QuotaExceeded) -> HTTPException:
    """402: the plan's monthly quota is used up. The message names the reset day."""
    return HTTPException(
        status.HTTP_402_PAYMENT_REQUIRED,
        str(exc),
        headers={
            "X-Hooklab-Quota": exc.metric,
            "X-Hooklab-Quota-Resets": exc.resets_at.isoformat(),
        },
    )
