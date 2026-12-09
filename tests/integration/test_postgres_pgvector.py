"""Proves the database Hook Lab depends on: Postgres with pgvector and SKIP LOCKED queue reads."""

from __future__ import annotations

import pytest

psycopg = pytest.importorskip("psycopg")

pytestmark = pytest.mark.integration


def test_pgvector_returns_nearest_neighbour(database_url: str) -> None:
    with psycopg.connect(database_url, autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute("CREATE TEMP TABLE items (id int PRIMARY KEY, embedding vector(3))")
        conn.execute("INSERT INTO items VALUES (1, '[1,0,0]'), (2, '[0,1,0]'), (3, '[0,0,1]')")
        conn.execute("CREATE INDEX ON items USING hnsw (embedding vector_l2_ops)")
        row = conn.execute(
            "SELECT id FROM items ORDER BY embedding <-> '[0.9,0.1,0]' LIMIT 1"
        ).fetchone()
    assert row == (1,)


def test_skip_locked_lets_two_workers_claim_different_jobs(database_url: str) -> None:
    with (
        psycopg.connect(database_url) as setup,
        psycopg.connect(database_url) as worker_a,
        psycopg.connect(database_url) as worker_b,
    ):
        setup.execute("DROP TABLE IF EXISTS m0_queue_probe")
        setup.execute("CREATE TABLE m0_queue_probe (id int PRIMARY KEY)")
        setup.execute("INSERT INTO m0_queue_probe VALUES (1), (2)")
        setup.commit()
        claim = "SELECT id FROM m0_queue_probe ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED"
        first = worker_a.execute(claim).fetchone()
        second = worker_b.execute(claim).fetchone()
        worker_a.rollback()
        worker_b.rollback()
        setup.execute("DROP TABLE m0_queue_probe")
        setup.commit()
    assert first == (1,)
    assert second == (2,)
