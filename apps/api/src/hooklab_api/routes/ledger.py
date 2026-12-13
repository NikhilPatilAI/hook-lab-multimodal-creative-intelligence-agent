"""Prediction Ledger (F6): connect YouTube read-only, link reports to Shorts, see calibration.

Google calls run in a worker thread with short timeouts and count against a per-workspace
limit. Tokens never appear in an answer; the callback answers 303 to the web app's Ledger.
"""

from __future__ import annotations

import uuid
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query, Response, status
from fastapi.concurrency import run_in_threadpool

from hooklab_api.limits import enforce
from hooklab_api.schemas import (
    ConnectionOut,
    ConnectOut,
    CorrelationOut,
    HandleIn,
    LedgerCalibrationOut,
    LedgerEntryOut,
    LedgerOut,
    LinkIn,
    OutlierOut,
    OwnOutliersOut,
    ShortOut,
    ShortsOut,
)
from hooklab_api.security import PrincipalDep
from hooklab_api.state import Db, DbDep
from hooklab_core.ledger.calibration import MIN_POINTS, Calibration
from hooklab_core.ledger.outliers import THRESHOLD as OUTLIER_THRESHOLD
from hooklab_core.ledger.outliers import Outlier
from hooklab_core.ledger.service import (
    Entry,
    LedgerError,
    LedgerService,
    LedgerUnavailable,
    config_from_settings,
)

router = APIRouter(tags=["ledger"])


def _service(db: Db) -> LedgerService:
    return LedgerService(db.engine, config_from_settings(db.settings))


def _failed(exc: LedgerError) -> HTTPException:
    code = (
        status.HTTP_503_SERVICE_UNAVAILABLE
        if isinstance(exc, LedgerUnavailable)
        else status.HTTP_502_BAD_GATEWAY
    )
    return HTTPException(code, str(exc))


def _entry(e: Entry) -> LedgerEntryOut:
    return LedgerEntryOut(
        id=e.id,
        report_id=e.report_id,
        youtube_video_id=e.youtube_video_id,
        title=e.title,
        published_at=e.published_at,
        duration_s=e.duration_s,
        predicted_rank=e.predicted_rank,
        predicted_low=e.predicted_low,
        predicted_high=e.predicted_high,
        model_version=e.model_version,
        pre_registered=e.pre_registered,
        retention_status=e.retention_status,
        watch_ratio_5s=e.watch_ratio_5s,
        relative_retention_5s=e.relative_retention_5s,
        views=e.views,
        likes=e.likes,
        comments=e.comments,
        counts_source=e.counts_source,  # type: ignore[arg-type]
        fetched_at=e.fetched_at,
    )


def _corr(c: Calibration) -> CorrelationOut:
    return CorrelationOut(status=c.status, n=c.n, rho=c.rho, ci_low=c.ci_low, ci_high=c.ci_high)


@router.get("/v1/ledger")
async def get_ledger(principal: PrincipalDep, db: DbDep) -> LedgerOut:
    svc = _service(db)
    ws = principal.workspace_id
    status_ = await run_in_threadpool(svc.status, ws)
    entries = await run_in_threadpool(svc.entries, ws)
    cal = await run_in_threadpool(svc.calibration, ws)
    own = await run_in_threadpool(svc.outliers, ws)
    conn = status_.connection
    return LedgerOut(
        google_ready=status_.google_ready,
        google_reason=status_.google_reason,
        monid_ready=status_.monid_ready,
        connection=(
            ConnectionOut(
                channel_id=conn.channel_id,
                channel_title=conn.channel_title,
                connected_at=conn.connected_at,
            )
            if conn
            else None
        ),
        handle=status_.handle,
        entries=[_entry(e) for e in entries],
        calibration=LedgerCalibrationOut(
            retention=_corr(cal.retention),
            views=_corr(cal.views),
            half_width=cal.half_width,
            posts_for_0_2=cal.posts_for_0_2,
            excluded_after_posting=cal.excluded_after_posting,
            min_points=MIN_POINTS,
        ),
        outliers=OwnOutliersOut(
            status=own.status,
            n=own.n,
            needed=own.needed,
            median=own.median,
            threshold=OUTLIER_THRESHOLD,
            above=[_outlier(o) for o in own.above],
            below=[_outlier(o) for o in own.below],
        ),
    )


def _outlier(o: Outlier) -> OutlierOut:
    return OutlierOut(
        entry_id=o.entry_id, title=o.title, watch_ratio_5s=o.value, robust_z=round(o.robust_z, 2)
    )


@router.post("/v1/youtube/connect")
async def connect_youtube(principal: PrincipalDep, db: DbDep) -> ConnectOut:
    """A Google sign in URL with read-only YouTube scopes, PKCE and a one-time state."""
    await enforce(db, "ledger", str(principal.workspace_id))
    try:
        url = await run_in_threadpool(
            _service(db).start_connect, principal.user_id, principal.workspace_id
        )
    except LedgerError as exc:
        raise _failed(exc) from exc
    return ConnectOut(url=url)


@router.get("/v1/youtube/callback", status_code=status.HTTP_303_SEE_OTHER)
async def youtube_callback(
    principal: PrincipalDep,
    db: DbDep,
    state: str = Query(default="", max_length=200),
    code: str = Query(default="", max_length=2000),
    error: str = Query(default="", max_length=200),
) -> Response:
    """Google sends the browser here (through the web proxy, with the session cookie)."""
    if error or not state or not code:
        message = "Google sign in was cancelled." if error else "Google sign in did not finish."
        return Response(
            status_code=status.HTTP_303_SEE_OTHER,
            headers={"Location": f"/ledger?error={quote(message)}"},
        )
    await enforce(db, "ledger", str(principal.workspace_id))
    try:
        await run_in_threadpool(
            _service(db).finish_connect,
            principal.user_id,
            principal.workspace_id,
            state=state,
            code=code,
        )
    except LedgerError as exc:
        return Response(
            status_code=status.HTTP_303_SEE_OTHER,
            headers={"Location": f"/ledger?error={quote(str(exc))}"},
        )
    return Response(
        status_code=status.HTTP_303_SEE_OTHER, headers={"Location": "/ledger?connected=1"}
    )


@router.delete("/v1/youtube/connection", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect_youtube(principal: PrincipalDep, db: DbDep) -> Response:
    """Revoke Hook Lab's access at Google and delete the sealed tokens."""
    if not await run_in_threadpool(_service(db).disconnect, principal.workspace_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "YouTube is not connected.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/v1/ledger/handle", status_code=status.HTTP_204_NO_CONTENT)
async def set_handle(body: HandleIn, principal: PrincipalDep, db: DbDep) -> Response:
    """Your own channel handle, for public counts without Google sign in."""
    try:
        await run_in_threadpool(_service(db).set_handle, principal.workspace_id, body.handle)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/v1/ledger/handle", status_code=status.HTTP_204_NO_CONTENT)
async def clear_handle(principal: PrincipalDep, db: DbDep) -> Response:
    if not await run_in_threadpool(_service(db).clear_handle, principal.workspace_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No handle is set.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/v1/ledger/shorts")
async def list_shorts(principal: PrincipalDep, db: DbDep) -> ShortsOut:
    await enforce(db, "ledger", str(principal.workspace_id))
    try:
        listing = await run_in_threadpool(_service(db).shorts, principal.workspace_id)
    except LedgerError as exc:
        raise _failed(exc) from exc
    return ShortsOut(
        source=listing.source,
        note=listing.note,
        shorts=[
            ShortOut(
                video_id=s.video_id,
                title=s.title,
                published_at=s.published_at,
                duration_s=s.duration_s,
                views=s.views,
                likes=s.likes,
                comments=s.comments,
                linked_entry=s.linked_entry,
                suggested_reports=s.suggested_reports,
            )
            for s in listing.shorts
        ],
    )


@router.post("/v1/ledger/entries", status_code=status.HTTP_201_CREATED)
async def link_short(body: LinkIn, principal: PrincipalDep, db: DbDep) -> LedgerEntryOut:
    await enforce(db, "ledger", str(principal.workspace_id))
    try:
        entry = await run_in_threadpool(
            _service(db).link, principal.workspace_id, body.report_id, body.video_id
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except LedgerError as exc:
        raise _failed(exc) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return _entry(entry)


@router.delete("/v1/ledger/entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unlink_short(entry_id: uuid.UUID, principal: PrincipalDep, db: DbDep) -> Response:
    if not await run_in_threadpool(_service(db).unlink, principal.workspace_id, entry_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such entry.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/v1/ledger/refresh")
async def refresh_ledger(principal: PrincipalDep, db: DbDep) -> list[LedgerEntryOut]:
    """Fetch retention and counts again for every linked Short (at most 50)."""
    await enforce(db, "ledger", str(principal.workspace_id))
    try:
        entries = await run_in_threadpool(_service(db).refresh, principal.workspace_id)
    except LedgerError as exc:
        raise _failed(exc) from exc
    return [_entry(e) for e in entries]
