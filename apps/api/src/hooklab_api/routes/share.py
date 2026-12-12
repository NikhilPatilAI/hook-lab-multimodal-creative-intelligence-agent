"""Share links: the owner creates, lists and revokes them; anyone with the token reads the
public projection (no sign-in, rate limited per IP)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.concurrency import run_in_threadpool

from hooklab_api.limits import enforce, request_ip
from hooklab_api.schemas import MomentOut, PublicReportOut, ShareLinkCreatedOut, ShareLinkOut
from hooklab_api.security import PrincipalDep
from hooklab_api.state import DbDep
from hooklab_core import share

router = APIRouter(tags=["share"])


def _link(link: share.ShareLink) -> ShareLinkOut:
    return ShareLinkOut(
        id=link.id, report_id=link.report_id, created_at=link.created_at, revoked_at=link.revoked_at
    )


@router.post("/v1/reports/{report_id}/share-links", status_code=status.HTTP_201_CREATED)
async def create_link(
    report_id: uuid.UUID, principal: PrincipalDep, db: DbDep
) -> ShareLinkCreatedOut:
    await enforce(db, "account", str(principal.workspace_id))
    try:
        token, link = await run_in_threadpool(
            share.create, db.engine, principal.workspace_id, report_id
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such report.") from exc
    return ShareLinkCreatedOut(**_link(link).model_dump(), token=token, path=f"/s/{token}")


@router.get("/v1/reports/{report_id}/share-links")
async def list_links(
    report_id: uuid.UUID, principal: PrincipalDep, db: DbDep
) -> list[ShareLinkOut]:
    try:
        links = await run_in_threadpool(
            share.list_links, db.engine, principal.workspace_id, report_id
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such report.") from exc
    return [_link(link) for link in links]


@router.delete("/v1/share-links/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_link(link_id: uuid.UUID, principal: PrincipalDep, db: DbDep) -> Response:
    if not await run_in_threadpool(share.revoke, db.engine, principal.workspace_id, link_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such link.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/v1/share/{share_token}")
async def public_report(share_token: str, request: Request, db: DbDep) -> PublicReportOut:
    """The public view behind a share link. Unknown and revoked tokens are the same 404."""
    await enforce(db, "share_public", request_ip(request, db.settings))
    view = await run_in_threadpool(share.public_report, db.engine, share_token)
    if view is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This link does not exist or was revoked.")
    return PublicReportOut(
        created_at=view.created_at,
        score_status=view.score_status,  # type: ignore[arg-type]
        model_version=view.model_version,
        value=view.value,
        value_kind=view.value_kind,  # type: ignore[arg-type]
        interval_90=view.interval_90,
        out_of_distribution=view.out_of_distribution,
        reason=view.reason,
        duration_s=view.duration_s,
        dead_windows=view.dead_windows,
        moments=[MomentOut(label=m.label, t=m.t, detail=m.detail) for m in view.moments],
        timings=[MomentOut(label=m.label, t=m.t, detail=m.detail) for m in view.timings],
    )
