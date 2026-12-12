"""Data export and account deletion (DPDP Act 2023 spirit)."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Response, status
from fastapi.concurrency import run_in_threadpool

from hooklab_api.limits import enforce
from hooklab_api.schemas import DeleteAccountIn, DeletedOut
from hooklab_api.security import PrincipalDep
from hooklab_api.state import DbDep
from hooklab_core import account
from hooklab_core.auth import dummy_verify, verify_password
from hooklab_core.db import repo
from hooklab_core.ledger.service import LedgerService, config_from_settings

router = APIRouter(tags=["account"])


@router.get(
    "/v1/account/export",
    response_class=Response,
    responses={200: {"content": {"application/zip": {}}, "description": "A ZIP of JSON files"}},
)
async def export_account(principal: PrincipalDep, db: DbDep) -> Response:
    await enforce(db, "account", str(principal.workspace_id))
    blob = await run_in_threadpool(account.export_zip, db.engine, principal.user_id)
    day = datetime.now(UTC).strftime("%Y-%m-%d")
    return Response(
        blob,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="hooklab-export-{day}.zip"',
            "Cache-Control": "no-store",
        },
    )


@router.post("/v1/account/delete")
async def delete_account(body: DeleteAccountIn, principal: PrincipalDep, db: DbDep) -> DeletedOut:
    """Delete the account for good. The password is asked again, so a stolen session or API key
    alone cannot erase someone's work."""

    def go() -> account.Deleted | None:
        found = repo.user_login(db.engine, principal.user_id)
        if found is None:
            dummy_verify(body.password)
            return None
        email, stored = found
        if not verify_password(stored, body.password):
            return None
        # Revoke Hook Lab's YouTube access at Google before the rows cascade away.
        LedgerService(db.engine, config_from_settings(db.settings)).disconnect_user(
            principal.user_id
        )
        return account.delete_account(db.engine, db.storage, principal.user_id, email)

    done = await run_in_threadpool(go)
    if done is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "That password is not right.")
    return DeletedOut(
        workspaces=done.workspaces,
        videos=done.videos,
        files=done.files,
        kept_shared_workspaces=done.kept_shared_workspaces,
    )
