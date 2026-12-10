"""Sign up, log in, log out (basic auth for M4; M13 adds OAuth and plans)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.concurrency import run_in_threadpool

from hooklab_api.limits import enforce, request_ip
from hooklab_api.schemas import LoginIn, MeOut, SignupIn, TokenOut
from hooklab_api.security import PrincipalDep, current_token_hash
from hooklab_api.state import DbDep
from hooklab_core.auth import (
    check_password_policy,
    dummy_verify,
    hash_password,
    new_token,
    normalize_email,
    verify_password,
)
from hooklab_core.db import repo

router = APIRouter(tags=["auth"])

_BAD_LOGIN = "Email or password is wrong."


def _issue(db: DbDep, principal: repo.Principal) -> TokenOut:
    token, digest = new_token()
    repo.store_token(db.engine, digest, principal, db.settings.token_ttl_days)
    return TokenOut(
        token=token,
        user_id=principal.user_id,
        workspace_id=principal.workspace_id,
        expires_in_days=db.settings.token_ttl_days,
    )


@router.post("/v1/auth/signup", status_code=status.HTTP_201_CREATED)
async def signup(body: SignupIn, request: Request, db: DbDep) -> TokenOut:
    await enforce(db, "signup_ip", request_ip(request, db.settings))
    try:
        email = normalize_email(body.email)
        check_password_policy(body.password)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc

    def create() -> TokenOut:
        principal = repo.create_account(
            db.engine,
            email=email,
            password_hash=hash_password(body.password),
            workspace_name=body.workspace_name.strip() or "My workspace",
        )
        return _issue(db, principal)

    try:
        return await run_in_threadpool(create)
    except repo.EmailTaken as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "An account with this email already exists."
        ) from exc


@router.post("/v1/auth/login")
async def login(body: LoginIn, request: Request, db: DbDep) -> TokenOut:
    # Count attempts per IP and per account, before the password is checked.
    await enforce(db, "login_ip", request_ip(request, db.settings))
    await enforce(db, "login_email", body.email.strip().lower())

    def check() -> TokenOut | None:
        try:
            email = normalize_email(body.email)
        except ValueError:
            dummy_verify(body.password)
            return None
        found = repo.find_login(db.engine, email)
        if found is None:
            dummy_verify(body.password)
            return None
        user_id, stored = found
        workspace_id = repo.primary_workspace(db.engine, user_id)
        if not verify_password(stored, body.password) or workspace_id is None:
            return None
        return _issue(db, repo.Principal(user_id=user_id, workspace_id=workspace_id))

    issued = await run_in_threadpool(check)
    if issued is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, _BAD_LOGIN)
    return issued


@router.post("/v1/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    principal: PrincipalDep, db: DbDep, token_hash: Annotated[str, Depends(current_token_hash)]
) -> Response:
    await run_in_threadpool(repo.revoke_token, db.engine, token_hash)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/v1/me")
async def me(principal: PrincipalDep) -> MeOut:
    return MeOut(user_id=principal.user_id, workspace_id=principal.workspace_id)
