"""API keys for MCP clients such as Claude Desktop. A key is shown once; only its hash is kept."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException, Response, status
from fastapi.concurrency import run_in_threadpool

from hooklab_api.limits import enforce
from hooklab_api.schemas import ApiKeyCreatedOut, ApiKeyIn, ApiKeyOut
from hooklab_api.security import PrincipalDep
from hooklab_api.state import DbDep
from hooklab_core.auth import new_api_key
from hooklab_core.db import repo

router = APIRouter(tags=["api-keys"])


@router.post("/v1/api-keys", status_code=status.HTTP_201_CREATED)
async def create_key(body: ApiKeyIn, principal: PrincipalDep, db: DbDep) -> ApiKeyCreatedOut:
    await enforce(db, "api_keys", str(principal.workspace_id))
    key, key_hash = new_api_key()
    row = await run_in_threadpool(
        repo.create_api_key, db.engine, principal, body.name.strip(), key_hash, key[:8]
    )
    return ApiKeyCreatedOut(
        id=row.id,
        name=row.name,
        prefix=row.prefix,
        created_at=row.created_at,
        last_used_at=row.last_used_at,
        key=key,
    )


@router.get("/v1/api-keys")
async def list_keys(principal: PrincipalDep, db: DbDep) -> list[ApiKeyOut]:
    rows = await run_in_threadpool(repo.list_api_keys, db.engine, principal.workspace_id)
    return [ApiKeyOut.model_validate(row, from_attributes=True) for row in rows]


@router.delete("/v1/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_key(key_id: uuid.UUID, principal: PrincipalDep, db: DbDep) -> Response:
    revoked = await run_in_threadpool(
        repo.revoke_api_key, db.engine, principal.workspace_id, key_id
    )
    if not revoked:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such API key.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
