"""Fixed-window rate limits stored in Postgres (no Redis: non-negotiable 11).

One atomic upsert per request counts the hit and returns the new count, so concurrent workers
never lose a hit. Keys are hashed before they are stored. ``max_hits == 0`` turns a limit off.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass

from sqlalchemy import Engine, text

_HIT = text(
    """
    INSERT INTO rate_limits (bucket, key, window_start, hits)
    VALUES (
        :bucket, :key,
        to_timestamp(floor(extract(epoch FROM now()) / :window) * :window), 1
    )
    ON CONFLICT (bucket, key, window_start) DO UPDATE SET hits = rate_limits.hits + 1
    RETURNING hits,
        extract(epoch FROM (window_start + make_interval(secs => :window) - now())) AS left_s
    """
)
_PRUNE = text(
    """
    DELETE FROM rate_limits
    WHERE bucket = :bucket AND key = :key
      AND window_start < now() - make_interval(secs => :window)
    """
)


@dataclass(frozen=True, slots=True)
class Limit:
    name: str
    max_hits: int
    window_s: int


@dataclass(frozen=True, slots=True)
class Decision:
    allowed: bool
    count: int
    retry_after_s: int


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def key_digest(key: str) -> str:
    """What the table stores for a key (a SHA-256), so callers can find a person's rows."""
    return _hash(key)


def hit(engine: Engine, limit: Limit, key: str) -> Decision:
    """Count one request against ``limit`` for ``key`` and say whether it may go ahead."""
    if limit.max_hits <= 0:
        return Decision(allowed=True, count=0, retry_after_s=0)
    params = {"bucket": limit.name, "key": _hash(key), "window": limit.window_s}
    with engine.begin() as conn:
        row = conn.execute(_HIT, params).one()
        conn.execute(_PRUNE, params)
    count, left_s = int(row[0]), float(row[1])
    allowed = count <= limit.max_hits
    return Decision(
        allowed=allowed, count=count, retry_after_s=0 if allowed else max(1, math.ceil(left_s))
    )
