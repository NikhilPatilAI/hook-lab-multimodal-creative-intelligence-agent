"""Script Doctor: score a hook before filming, rewrite it, and run the blind voice test.

Every route is scoped to the caller's workspace (another workspace's run or test is a 404). The
scores come from the trained text scorer; the language model only writes the rewrites.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field

from hooklab_api.limits import enforce
from hooklab_api.security import PrincipalDep
from hooklab_api.state import DbDep, ScriptDep
from hooklab_core.script import store
from hooklab_core.script.doctor import DoctorResult
from hooklab_core.script.service import BlindTest, NotFound
from hooklab_core.script.store import RunRow

router = APIRouter(tags=["script"])


class DoctorIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    script: str = Field(min_length=1, max_length=5000)
    voice_id: uuid.UUID | None = None


class ScriptRunOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID | None
    voice_id: uuid.UUID | None
    created_at: datetime | None
    result: DoctorResult


class ScriptRunSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    voice_id: uuid.UUID | None
    created_at: datetime
    hook: str


class BlindTestOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    run_id: uuid.UUID
    options: list[str]
    choice: int | None
    # Revealed only once the creator has picked.
    voiced_index: int | None
    picked_voiced: bool | None


class ChoiceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    choice: int = Field(ge=0, le=1)


def _run_out(row: RunRow) -> ScriptRunOut:
    return ScriptRunOut(
        id=row.id,
        voice_id=row.voice_id,
        created_at=row.created_at,
        result=DoctorResult.model_validate(row.result),
    )


def _test_out(test: BlindTest) -> BlindTestOut:
    picked = None
    if test.choice is not None and test.voiced_index is not None:
        picked = test.choice == test.voiced_index
    return BlindTestOut(
        id=test.id,
        run_id=test.run_id,
        options=test.options,
        choice=test.choice,
        voiced_index=test.voiced_index if test.choice is not None else None,
        picked_voiced=picked,
    )


@router.post("/v1/script/doctor", status_code=status.HTTP_201_CREATED)
async def doctor(
    body: DoctorIn, principal: PrincipalDep, db: DbDep, svc: ScriptDep
) -> ScriptRunOut:
    """Score the script's hook, write five rewrites and rank them with the trained model."""
    await enforce(db, "script", str(principal.workspace_id))
    try:
        run_id, result = await run_in_threadpool(
            svc.analyze, principal.workspace_id, body.script, body.voice_id
        )
    except NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    if run_id is None:  # pragma: no cover (the API always has a database here)
        return ScriptRunOut(id=None, voice_id=body.voice_id, created_at=None, result=result)
    row = await run_in_threadpool(svc.run, principal.workspace_id, run_id)
    return _run_out(row)


@router.get("/v1/script/runs")
async def list_runs(principal: PrincipalDep, svc: ScriptDep) -> list[ScriptRunSummary]:
    engine = svc.engine
    if engine is None:  # pragma: no cover
        return []
    rows = await run_in_threadpool(store.list_runs, engine, principal.workspace_id)
    return [
        ScriptRunSummary(
            id=r.id, voice_id=r.voice_id, created_at=r.created_at, hook=str(r.result["hook"])
        )
        for r in rows
    ]


@router.get("/v1/script/runs/{script_run_id}")
async def get_run(
    script_run_id: uuid.UUID, principal: PrincipalDep, svc: ScriptDep
) -> ScriptRunOut:
    try:
        row = await run_in_threadpool(svc.run, principal.workspace_id, script_run_id)
    except NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return _run_out(row)


@router.post("/v1/script/runs/{script_run_id}/blind-test", status_code=status.HTTP_201_CREATED)
async def start_blind_test(
    script_run_id: uuid.UUID, principal: PrincipalDep, db: DbDep, svc: ScriptDep
) -> BlindTestOut:
    """Two rewrites of the run's hook, one in the creator's voice, in random order."""
    try:
        await run_in_threadpool(svc.run, principal.workspace_id, script_run_id)
    except NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    await enforce(db, "script", str(principal.workspace_id))
    try:
        test = await run_in_threadpool(svc.blind_test, principal.workspace_id, script_run_id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return _test_out(test)


@router.post("/v1/voice-tests/{test_id}")
async def answer_blind_test(
    test_id: uuid.UUID, body: ChoiceIn, principal: PrincipalDep, svc: ScriptDep
) -> BlindTestOut:
    """Record which option sounds like the creator; the first answer stands."""
    try:
        test = await run_in_threadpool(svc.answer, principal.workspace_id, test_id, body.choice)
    except NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return _test_out(test)
