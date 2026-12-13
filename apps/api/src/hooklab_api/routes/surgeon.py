"""Hook Surgeon: start a search on a report, follow it, play its variants, export the chosen one.

Every route is scoped to the caller's workspace (another workspace's run is a 404). Variant files
are served only by names the run itself recorded.
"""

from __future__ import annotations

import re
import uuid
from typing import Final, Literal

from fastapi import APIRouter, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from hooklab_api.limits import enforce, quota_refused
from hooklab_api.security import PrincipalDep
from hooklab_api.state import DbDep
from hooklab_core.billing.quota import QuotaExceeded
from hooklab_core.captions import MAX_WORD_CHARS
from hooklab_core.db import repo
from hooklab_core.storage import StorageError
from hooklab_core.surgeon import store
from hooklab_core.surgeon.edits import COLD_PHRASE_MAX_CHARS
from hooklab_core.surgeon.run import SurgeonReport

router = APIRouter(tags=["surgeon"])

_FILE: Final = re.compile(r"^(original|v\d{1,3}|export-var\d{1,3})$")
_ACTIVE: Final = frozenset({"queued", "running"})

RunStatus = Literal["queued", "running", "succeeded", "failed"]


class ExportOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variant_id: str
    status: RunStatus
    file: str | None
    error: str | None


class SurgeonRunOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    report_id: uuid.UUID
    job_id: uuid.UUID
    status: RunStatus
    progress: str | None
    error: str | None
    cold_open_phrase: str | None = Field(description="The moment the creator asked to open on.")
    result: SurgeonReport | None
    export: ExportOut | None


class CaptionFixIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    index: int = Field(ge=0, le=10_000)
    text: str = Field(min_length=1, max_length=MAX_WORD_CHARS)


class SurgeonIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    caption_fixes: list[CaptionFixIn] = Field(
        default_factory=list,
        max_length=500,
        description="Caption review: words to write differently, by transcript word index.",
    )
    cold_open: str | None = Field(
        default=None,
        max_length=COLD_PHRASE_MAX_CHARS,
        description="Words from the moment to open on, as said in the video (optional).",
    )


class ExportIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variant_id: str = Field(pattern=r"^var\d{1,3}$")


def _status(job_status: str | None) -> RunStatus:
    if job_status in ("queued", "running", "succeeded"):
        return job_status  # type: ignore[return-value]
    return "failed"


def _out(db: DbDep, run: store.SurgeonRunRow) -> SurgeonRunOut:
    st = _status(run.job_status)
    export = None
    if run.export_variant is not None:
        export = ExportOut(
            variant_id=run.export_variant,
            status=_status(run.export_status),
            file=run.export_key.rsplit("/", 1)[-1] if run.export_key else None,
            error=run.export_error if _status(run.export_status) == "failed" else None,
        )
    return SurgeonRunOut(
        id=run.id,
        report_id=run.report_id,
        job_id=run.job_id,
        status=st,
        progress=store.last_event(db.engine, run.job_id) if st in _ACTIVE else None,
        error=run.job_error if st == "failed" else None,
        cold_open_phrase=run.cold_open_phrase,
        result=None if run.result is None else SurgeonReport.model_validate(run.result),
        export=export,
    )


@router.post("/v1/reports/{report_id}/surgeon", status_code=status.HTTP_202_ACCEPTED)
async def start_surgeon(
    report_id: uuid.UUID, principal: PrincipalDep, db: DbDep, body: SurgeonIn | None = None
) -> SurgeonRunOut:
    """Start a Hook Surgeon search on a report; a search already running is returned instead.
    ``cold_open`` names a moment to open on; its words are found in the transcript."""
    phrase = " ".join((body.cold_open or "").split()) if body is not None else ""
    fixes = {f.index: f.text for f in body.caption_fixes} if body is not None else {}
    report = await run_in_threadpool(repo.get_report, db.engine, principal.workspace_id, report_id)
    if report is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such report.")
    current = await run_in_threadpool(
        store.latest_run, db.engine, principal.workspace_id, report_id
    )
    if current is not None and current.job_status in _ACTIVE:
        return await run_in_threadpool(_out, db, current)
    await enforce(db, "surgeon", str(principal.workspace_id))
    try:
        run_id, _job = await run_in_threadpool(
            lambda: store.create_run(
                db.engine,
                workspace_id=principal.workspace_id,
                report_id=report_id,
                video_id=report.video_id,
                cold_open_phrase=phrase or None,
                caption_fixes=fixes or None,
            )
        )
    except QuotaExceeded as exc:
        raise quota_refused(exc) from exc
    run = await run_in_threadpool(store.get_run, db.engine, principal.workspace_id, run_id)
    if run is None:  # pragma: no cover (just created in this workspace)
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "The run was not saved.")
    return await run_in_threadpool(_out, db, run)


@router.get("/v1/reports/{report_id}/surgeon")
async def latest_surgeon(report_id: uuid.UUID, principal: PrincipalDep, db: DbDep) -> SurgeonRunOut:
    run = await run_in_threadpool(store.latest_run, db.engine, principal.workspace_id, report_id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hook Surgeon has not run on this report.")
    return await run_in_threadpool(_out, db, run)


@router.get("/v1/surgeon/{run_id}")
async def get_surgeon(run_id: uuid.UUID, principal: PrincipalDep, db: DbDep) -> SurgeonRunOut:
    run = await run_in_threadpool(store.get_run, db.engine, principal.workspace_id, run_id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such Hook Surgeon run.")
    return await run_in_threadpool(_out, db, run)


def _recorded_files(run: store.SurgeonRunRow) -> set[str]:
    names: set[str] = set()
    result = run.result or {}
    original = result.get("original") or {}
    if original.get("file"):
        names.add(str(original["file"]))
    names.update(str(v["file"]) for v in result.get("variants", []) if v.get("file"))
    if run.export_key:
        names.add(run.export_key.rsplit("/", 1)[-1])
    return names


@router.get(
    "/v1/surgeon/{run_id}/files/{name}",
    response_class=FileResponse,
    description="A variant's 360p proxy (v1, v2, ...), the original proxy (original) or the "
    "export (export-var1, ...), as MP4. Supports Range.",
)
async def get_surgeon_file(
    run_id: uuid.UUID, name: str, principal: PrincipalDep, db: DbDep
) -> FileResponse:
    run = await run_in_threadpool(store.get_run, db.engine, principal.workspace_id, run_id)
    filename = f"{name}.mp4"
    if run is None or not _FILE.match(name) or filename not in _recorded_files(run):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such file.")
    try:
        with db.storage.local_path(store.run_key(run.id, filename)) as path:
            local = path
    except StorageError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "The file is gone.") from None
    download = name.startswith("export-")
    return FileResponse(
        local,
        media_type="video/mp4",
        filename=f"hooklab-{filename}" if download else None,
        content_disposition_type="attachment" if download else "inline",
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
    )


@router.post("/v1/surgeon/{run_id}/export", status_code=status.HTTP_202_ACCEPTED)
async def export_variant(
    run_id: uuid.UUID, body: ExportIn, principal: PrincipalDep, db: DbDep
) -> SurgeonRunOut:
    """Render the chosen variant again from the original at full resolution."""
    run = await run_in_threadpool(store.get_run, db.engine, principal.workspace_id, run_id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such Hook Surgeon run.")
    variants = {v.get("id"): v for v in (run.result or {}).get("variants", [])}
    chosen = variants.get(body.variant_id)
    if chosen is None or chosen.get("error"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such variant in this run.")
    if run.export_variant == body.variant_id and run.export_status in _ACTIVE | {"succeeded"}:
        return await run_in_threadpool(_out, db, run)
    await enforce(db, "surgeon", str(principal.workspace_id))
    await run_in_threadpool(
        lambda: store.request_export(
            db.engine, workspace_id=principal.workspace_id, run=run, variant_id=body.variant_id
        )
    )
    fresh = await run_in_threadpool(store.get_run, db.engine, principal.workspace_id, run_id)
    if fresh is None:  # pragma: no cover (read back in the same workspace)
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "The export was not saved.")
    return await run_in_threadpool(_out, db, fresh)
