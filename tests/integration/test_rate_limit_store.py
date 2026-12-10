"""Fixed-window rate limits in Postgres: atomic counting, separate keys, windows that roll."""

from __future__ import annotations

import threading

import pytest
from sqlalchemy import Engine, select

from hooklab_core.db.tables import rate_limits
from hooklab_core.ratelimit import Limit, hit

pytestmark = pytest.mark.integration


def test_allows_up_to_the_limit_then_refuses_with_a_wait(pg_engine: Engine) -> None:
    limit = Limit("login_email", max_hits=3, window_s=900)
    decisions = [hit(pg_engine, limit, "a@example.com") for _ in range(4)]
    assert [d.allowed for d in decisions] == [True, True, True, False]
    assert 0 < decisions[-1].retry_after_s <= 900
    assert decisions[-1].count == 4


def test_keys_and_buckets_count_separately(pg_engine: Engine) -> None:
    limit = Limit("login_email", max_hits=1, window_s=900)
    assert hit(pg_engine, limit, "a@example.com").allowed
    assert hit(pg_engine, limit, "b@example.com").allowed
    assert hit(pg_engine, Limit("signup_ip", max_hits=1, window_s=900), "a@example.com").allowed
    assert not hit(pg_engine, limit, "a@example.com").allowed


def test_keys_are_stored_hashed(pg_engine: Engine) -> None:
    hit(pg_engine, Limit("login_email", max_hits=5, window_s=60), "private@example.com")
    with pg_engine.connect() as conn:
        stored = conn.execute(select(rate_limits.c.key)).scalars().all()
    assert stored
    assert all("private" not in key and len(key) == 64 for key in stored)


def test_concurrent_hits_are_all_counted(pg_engine: Engine) -> None:
    limit = Limit("upload_workspace", max_hits=1000, window_s=3600)
    counts: list[int] = []
    lock = threading.Lock()

    def worker() -> None:
        for _ in range(5):
            decision = hit(pg_engine, limit, "ws")
            with lock:
                counts.append(decision.count)

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(counts) == list(range(1, 21))


def test_a_disabled_limit_always_allows(pg_engine: Engine) -> None:
    limit = Limit("login_email", max_hits=0, window_s=60)
    assert all(hit(pg_engine, limit, "x").allowed for _ in range(3))
