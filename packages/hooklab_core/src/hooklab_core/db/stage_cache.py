"""Stage cache in Postgres, keyed by (video_sha256, stage, version) like the file cache.

Results are content addressed and shared across workspaces: a hit only returns data derived
from a file the uploader already holds (see docs/THREAT_MODEL.md when M11 writes it).
"""

from __future__ import annotations

from typing import TypeVar

from pydantic import BaseModel, ValidationError
from sqlalchemy import ColumnElement, Engine, delete, select
from sqlalchemy.dialects.postgresql import insert

from hooklab_core.cache import check_stage_key
from hooklab_core.db.tables import stage_results

M = TypeVar("M", bound=BaseModel)


class PgStageCache:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def _key(self, sha256: str, stage: str, version: str) -> list[ColumnElement[bool]]:
        check_stage_key(sha256, stage, version)
        return [
            stage_results.c.video_sha256 == sha256,
            stage_results.c.stage == stage,
            stage_results.c.version == version,
        ]

    def get(self, sha256: str, stage: str, version: str, model: type[M]) -> M | None:
        key = self._key(sha256, stage, version)
        with self.engine.connect() as conn:
            payload = conn.execute(select(stage_results.c.payload).where(*key)).scalar_one_or_none()
        if payload is None:
            return None
        try:
            return model.model_validate(payload)
        except ValidationError:
            with self.engine.begin() as conn:
                conn.execute(delete(stage_results).where(*key))
            return None

    def put(self, sha256: str, stage: str, version: str, value: BaseModel) -> None:
        check_stage_key(sha256, stage, version)
        payload = value.model_dump(mode="json")
        statement = insert(stage_results).values(
            video_sha256=sha256, stage=stage, version=version, payload=payload
        )
        statement = statement.on_conflict_do_update(
            index_elements=["video_sha256", "stage", "version"],
            set_={"payload": statement.excluded.payload},
        )
        with self.engine.begin() as conn:
            conn.execute(statement)
