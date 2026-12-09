"""Bearer token authentication. Tokens are looked up by their SHA-256 only."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from hooklab_api.state import DbDep
from hooklab_core.auth import hash_token
from hooklab_core.db import repo

_bearer = HTTPBearer(auto_error=False)


def _unauthorized() -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Sign in to continue.",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def current_principal(
    db: DbDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> repo.Principal:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized()
    principal = await run_in_threadpool(
        repo.principal_for_token, db.engine, hash_token(credentials.credentials)
    )
    if principal is None:
        raise _unauthorized()
    return principal


async def current_token_hash(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> str:
    if credentials is None:
        raise _unauthorized()
    return hash_token(credentials.credentials)


PrincipalDep = Annotated[repo.Principal, Depends(current_principal)]
