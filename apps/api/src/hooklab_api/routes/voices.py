"""Creator Voice: upload past scripts or caption files, read the style profile, delete it.

The uploads are the creator's own text, sent as JSON (the web app reads the files in the
browser). They are untrusted data: only counted, searched and quoted inside data blocks.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException, Response, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, field_validator

from hooklab_api.limits import enforce
from hooklab_api.security import PrincipalDep
from hooklab_api.state import DbDep, ScriptDep
from hooklab_core.script import store
from hooklab_core.script.service import NotFound
from hooklab_core.script.store import VoiceLimit, VoiceRow
from hooklab_core.script.voice import (
    ALLOWED_SUFFIXES,
    MAX_DOC_CHARS,
    MAX_DOCS,
    VoiceDoc,
)

router = APIRouter(tags=["voices"])

SAMPLE_LINES = 5


class DocIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    text: str = Field(max_length=MAX_DOC_CHARS)

    @field_validator("name")
    @classmethod
    def _suffix(cls, value: str) -> str:
        if not value.lower().endswith(ALLOWED_SUFFIXES):
            raise ValueError(f"only {', '.join(ALLOWED_SUFFIXES)} files")
        return value


class VoiceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)
    documents: list[DocIn] = Field(min_length=1, max_length=MAX_DOCS)


class ProfileOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    line_count: int
    word_count: int
    mean_words_per_line: float
    hindi_share: float
    devanagari_share: float
    question_rate: float
    exclaim_rate: float
    addresses_viewer_rate: float
    warning_rate: float
    greeting_rate: float
    signature_phrases: list[str]
    vocabulary: list[str]
    sample_lines: list[str]


class TallyOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answered: int
    picked_voiced: int


class VoiceOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    name: str
    created_at: datetime
    profile: ProfileOut
    blind_tests: TallyOut


def _out(row: VoiceRow, tally: dict[str, int]) -> VoiceOut:
    p = row.profile
    fields = p.model_dump(exclude={"lines"})
    return VoiceOut(
        id=row.id,
        name=row.name,
        created_at=row.created_at,
        profile=ProfileOut(**fields, sample_lines=p.lines[:SAMPLE_LINES]),
        blind_tests=TallyOut(**tally),
    )


@router.post("/v1/voices", status_code=status.HTTP_201_CREATED)
async def create_voice(
    body: VoiceIn, principal: PrincipalDep, db: DbDep, svc: ScriptDep
) -> VoiceOut:
    """Build a style profile and a few-shot index from the creator's own scripts or captions."""
    await enforce(db, "voices", str(principal.workspace_id))
    docs = [VoiceDoc(name=d.name, text=d.text) for d in body.documents]
    try:
        row = await run_in_threadpool(svc.create_voice, principal.workspace_id, body.name, docs)
    except VoiceLimit as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return _out(row, {"answered": 0, "picked_voiced": 0})


@router.get("/v1/voices")
async def list_voices(principal: PrincipalDep, db: DbDep, svc: ScriptDep) -> list[VoiceOut]:
    rows = await run_in_threadpool(store.list_voices, db.engine, principal.workspace_id)
    out = []
    for row in rows:
        tally = await run_in_threadpool(svc.tally, principal.workspace_id, row.id)
        out.append(_out(row, tally))
    return out


@router.get("/v1/voices/{voice_id}")
async def get_voice(voice_id: uuid.UUID, principal: PrincipalDep, svc: ScriptDep) -> VoiceOut:
    try:
        row = await run_in_threadpool(svc.voice, principal.workspace_id, voice_id)
    except NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    tally = await run_in_threadpool(svc.tally, principal.workspace_id, voice_id)
    return _out(row, tally)


@router.delete("/v1/voices/{voice_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_voice(voice_id: uuid.UUID, principal: PrincipalDep, db: DbDep) -> Response:
    deleted = await run_in_threadpool(
        store.delete_voice, db.engine, principal.workspace_id, voice_id
    )
    if not deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such voice in this workspace.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
