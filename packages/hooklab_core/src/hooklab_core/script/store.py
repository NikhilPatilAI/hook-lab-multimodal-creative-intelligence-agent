"""Creator voices, their lines, Script Doctor runs and blind tests in Postgres.

Every read and write is scoped to one workspace. Voice lines are the creator's own text and
stay untrusted data; their E5 vectors live in pgvector, so the nearest examples come from one
``ORDER BY embedding <=> query`` (no second vector store).
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from sqlalchemy import Engine, delete, func, insert, select, text, update

from hooklab_core.db.tables import creator_voices, script_runs, voice_lines, voice_tests
from hooklab_core.script.voice import VoiceProfile, index_lines, nearest_lines

MAX_VOICES: Final = 20


class VoiceLimit(ValueError):
    """The workspace already has the most voices it may keep."""


@dataclass(frozen=True, slots=True)
class VoiceRow:
    id: uuid.UUID
    name: str
    profile: VoiceProfile
    created_at: datetime


@dataclass(frozen=True, slots=True)
class RunRow:
    id: uuid.UUID
    voice_id: uuid.UUID | None
    script: str
    result: dict[str, Any]
    created_at: datetime


@dataclass(frozen=True, slots=True)
class BlindTestRow:
    id: uuid.UUID
    run_id: uuid.UUID
    voice_id: uuid.UUID | None
    options: list[str]
    voiced_index: int
    choice: int | None
    created_at: datetime


def _vector(values: Sequence[float]) -> str:
    return "[" + ",".join(f"{v:.7g}" for v in values) + "]"


def create_voice(
    engine: Engine,
    workspace_id: uuid.UUID,
    name: str,
    profile: VoiceProfile,
    vectors: Sequence[Sequence[float]] | None,
) -> uuid.UUID:
    lines = index_lines(profile)
    if vectors is not None and len(vectors) != len(lines):
        raise ValueError("one vector per indexed line")
    with engine.begin() as conn:
        count = conn.execute(
            select(func.count())
            .select_from(creator_voices)
            .where(creator_voices.c.workspace_id == workspace_id)
        ).scalar_one()
        if count >= MAX_VOICES:
            raise VoiceLimit(f"a workspace keeps at most {MAX_VOICES} voices; delete one first")
        voice_id: uuid.UUID = conn.execute(
            insert(creator_voices)
            .values(workspace_id=workspace_id, name=name, profile=profile.model_dump())
            .returning(creator_voices.c.id)
        ).scalar_one()
        for i, line in enumerate(lines):
            conn.execute(
                text(
                    "INSERT INTO voice_lines (voice_id, idx, workspace_id, text, embedding) "
                    "VALUES (:voice, :idx, :ws, :text, CAST(:vec AS vector))"
                ),
                {
                    "voice": voice_id,
                    "idx": i,
                    "ws": workspace_id,
                    "text": line,
                    "vec": None if vectors is None else _vector(vectors[i]),
                },
            )
    return voice_id


def _voice(row: Any) -> VoiceRow:
    return VoiceRow(
        id=row.id,
        name=row.name,
        profile=VoiceProfile.model_validate(row.profile),
        created_at=row.created_at,
    )


def get_voice(engine: Engine, workspace_id: uuid.UUID, voice_id: uuid.UUID) -> VoiceRow | None:
    with engine.connect() as conn:
        row = conn.execute(
            select(creator_voices).where(
                creator_voices.c.id == voice_id, creator_voices.c.workspace_id == workspace_id
            )
        ).first()
    return None if row is None else _voice(row)


def list_voices(engine: Engine, workspace_id: uuid.UUID) -> list[VoiceRow]:
    with engine.connect() as conn:
        rows = conn.execute(
            select(creator_voices)
            .where(creator_voices.c.workspace_id == workspace_id)
            .order_by(creator_voices.c.created_at.desc())
        ).all()
    return [_voice(r) for r in rows]


def delete_voice(engine: Engine, workspace_id: uuid.UUID, voice_id: uuid.UUID) -> bool:
    with engine.begin() as conn:
        done = conn.execute(
            delete(creator_voices).where(
                creator_voices.c.id == voice_id, creator_voices.c.workspace_id == workspace_id
            )
        )
    return bool(done.rowcount)


def voice_examples(
    engine: Engine,
    workspace_id: uuid.UUID,
    voice_id: uuid.UUID,
    query: str,
    query_vector: Sequence[float] | None,
    k: int,
) -> list[str]:
    """The creator's lines nearest to ``query``: pgvector cosine when the lines and the query
    are embedded, shared words otherwise."""
    with engine.connect() as conn:
        if query_vector is not None:
            rows = conn.execute(
                text(
                    "SELECT text FROM voice_lines WHERE workspace_id = :ws AND voice_id = :voice "
                    "AND embedding IS NOT NULL ORDER BY embedding <=> CAST(:vec AS vector), idx "
                    "LIMIT :k"
                ),
                {"ws": workspace_id, "voice": voice_id, "vec": _vector(query_vector), "k": k},
            ).all()
            if rows:
                return [r[0] for r in rows]
        lines = (
            conn.execute(
                select(voice_lines.c.text)
                .where(
                    voice_lines.c.workspace_id == workspace_id, voice_lines.c.voice_id == voice_id
                )
                .order_by(voice_lines.c.idx)
            )
            .scalars()
            .all()
        )
    return nearest_lines(query, list(lines), None, None, k=k)


def save_run(
    engine: Engine,
    workspace_id: uuid.UUID,
    voice_id: uuid.UUID | None,
    script: str,
    result: dict[str, Any],
) -> uuid.UUID:
    with engine.begin() as conn:
        run_id: uuid.UUID = conn.execute(
            insert(script_runs)
            .values(workspace_id=workspace_id, voice_id=voice_id, script=script, result=result)
            .returning(script_runs.c.id)
        ).scalar_one()
    return run_id


def _run(row: Any) -> RunRow:
    return RunRow(
        id=row.id,
        voice_id=row.voice_id,
        script=row.script,
        result=row.result,
        created_at=row.created_at,
    )


def get_run(engine: Engine, workspace_id: uuid.UUID, run_id: uuid.UUID) -> RunRow | None:
    with engine.connect() as conn:
        row = conn.execute(
            select(script_runs).where(
                script_runs.c.id == run_id, script_runs.c.workspace_id == workspace_id
            )
        ).first()
    return None if row is None else _run(row)


def list_runs(engine: Engine, workspace_id: uuid.UUID, limit: int = 20) -> list[RunRow]:
    with engine.connect() as conn:
        rows = conn.execute(
            select(script_runs)
            .where(script_runs.c.workspace_id == workspace_id)
            .order_by(script_runs.c.created_at.desc())
            .limit(limit)
        ).all()
    return [_run(r) for r in rows]


def _blind(row: Any) -> BlindTestRow:
    return BlindTestRow(
        id=row.id,
        run_id=row.run_id,
        voice_id=row.voice_id,
        options=list(row.options),
        voiced_index=row.voiced_index,
        choice=row.choice,
        created_at=row.created_at,
    )


def create_test(
    engine: Engine,
    workspace_id: uuid.UUID,
    run_id: uuid.UUID,
    voice_id: uuid.UUID | None,
    options: Sequence[str],
    voiced_index: int,
) -> BlindTestRow:
    if len(options) != 2 or voiced_index not in (0, 1):
        raise ValueError("a blind test has two options and one of them is voiced")
    with engine.begin() as conn:
        row = conn.execute(
            insert(voice_tests)
            .values(
                workspace_id=workspace_id,
                run_id=run_id,
                voice_id=voice_id,
                options=list(options),
                voiced_index=voiced_index,
            )
            .returning(*voice_tests.c)
        ).one()
    return _blind(row)


def answer_test(
    engine: Engine, workspace_id: uuid.UUID, test_id: uuid.UUID, choice: int
) -> BlindTestRow | None:
    """Record the creator's pick once; a second answer changes nothing."""
    if choice not in (0, 1):
        raise ValueError("choice is 0 or 1")
    with engine.begin() as conn:
        conn.execute(
            update(voice_tests)
            .where(
                voice_tests.c.id == test_id,
                voice_tests.c.workspace_id == workspace_id,
                voice_tests.c.choice.is_(None),
            )
            .values(choice=choice, answered_at=func.now())
        )
        row = conn.execute(
            select(voice_tests).where(
                voice_tests.c.id == test_id, voice_tests.c.workspace_id == workspace_id
            )
        ).first()
    return None if row is None else _blind(row)


def blind_tally(engine: Engine, workspace_id: uuid.UUID, voice_id: uuid.UUID) -> tuple[int, int]:
    """(answered blind tests, times the voiced rewrite was picked) for one voice."""
    with engine.connect() as conn:
        row = conn.execute(
            select(
                func.count(),
                func.count().filter(voice_tests.c.choice == voice_tests.c.voiced_index),
            ).where(
                voice_tests.c.workspace_id == workspace_id,
                voice_tests.c.voice_id == voice_id,
                voice_tests.c.choice.is_not(None),
            )
        ).one()
    return int(row[0]), int(row[1])
