"""The Postgres stage cache keeps the file cache's contract: same key, same idempotence."""

from __future__ import annotations

import pytest
from sqlalchemy import Engine, func, insert, select

from hooklab_core.cache import StageStore
from hooklab_core.db.stage_cache import PgStageCache
from hooklab_core.db.tables import stage_results
from hooklab_core.perception.schema import AudioResult

pytestmark = pytest.mark.integration

SHA = "b" * 64
AUDIO = AudioResult(
    has_audio=True,
    leading_silence_s=1.25,
    window_dbfs=[-60.0, -20.5],
    mean_dbfs=-24.0,
    peak_dbfs=-1.0,
    slope_db_per_s=3.5,
)


def test_it_is_a_stage_store(pg_engine: Engine) -> None:
    assert isinstance(PgStageCache(pg_engine), StageStore)


def test_round_trip_and_miss(pg_engine: Engine) -> None:
    cache = PgStageCache(pg_engine)
    assert cache.get(SHA, "audio", "v1", AudioResult) is None
    cache.put(SHA, "audio", "v1", AUDIO)
    assert cache.get(SHA, "audio", "v1", AudioResult) == AUDIO
    assert cache.get(SHA, "audio", "v2", AudioResult) is None


def test_put_twice_keeps_one_row(pg_engine: Engine) -> None:
    cache = PgStageCache(pg_engine)
    cache.put(SHA, "audio", "v1", AUDIO)
    cache.put(SHA, "audio", "v1", AUDIO.model_copy(update={"mean_dbfs": -10.0}))
    assert cache.get(SHA, "audio", "v1", AudioResult).mean_dbfs == -10.0  # type: ignore[union-attr]
    with pg_engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(stage_results)).scalar_one() == 1


def test_a_stale_payload_is_dropped(pg_engine: Engine) -> None:
    with pg_engine.begin() as conn:
        conn.execute(
            insert(stage_results).values(
                video_sha256=SHA, stage="audio", version="v1", payload={"old": "shape"}
            )
        )
    cache = PgStageCache(pg_engine)
    assert cache.get(SHA, "audio", "v1", AudioResult) is None
    with pg_engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(stage_results)).scalar_one() == 0


def test_unsafe_keys_are_refused(pg_engine: Engine) -> None:
    cache = PgStageCache(pg_engine)
    with pytest.raises(ValueError):
        cache.get("not-a-sha", "audio", "v1", AudioResult)
    with pytest.raises(ValueError):
        cache.put(SHA, "../audio", "v1", AUDIO)
