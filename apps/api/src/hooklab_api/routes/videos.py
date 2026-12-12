"""Upload a video and queue its analysis.

The body is the raw file (``Content-Type: application/octet-stream``), streamed to a temp file
with the size cap enforced while reading, so an oversize upload never fills the disk. Then the
M2 checks run: extension, magic bytes, ffprobe, duration and resolution caps.
"""

from __future__ import annotations

import hashlib
import shutil
import tempfile
import unicodedata
import uuid
from pathlib import Path, PurePath
from typing import Annotated, Final

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse

from hooklab_api.limits import enforce, quota_refused
from hooklab_api.schemas import UploadOut, VideoOut
from hooklab_api.security import PrincipalDep
from hooklab_api.state import DbDep
from hooklab_core.billing import quota
from hooklab_core.billing.quota import QuotaExceeded
from hooklab_core.db import repo
from hooklab_core.media.validate import ALLOWED_EXTENSIONS, UploadRejected, validate_upload
from hooklab_core.storage import StorageError, video_key

router = APIRouter(tags=["videos"])

_TYPE_CODES: Final = frozenset({"bad_extension", "bad_magic", "container_mismatch"})
_SIZE_CODES: Final = frozenset({"too_large"})
_MEDIA_TYPES: Final = {".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm"}
_BODY: Final = {
    "required": True,
    "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
}


def clean_filename(raw: str) -> str:
    """The base name only, printable, at most 200 characters."""
    name = PurePath(raw.replace("\\", "/")).name
    name = "".join(ch for ch in name if unicodedata.category(ch)[0] != "C").strip()
    return name[-200:] or "upload"


def _reject(code: str, message: str) -> JSONResponse:
    if code in _TYPE_CODES:
        http = status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
    elif code in _SIZE_CODES:
        http = status.HTTP_413_CONTENT_TOO_LARGE
    elif code == "empty":
        http = status.HTTP_400_BAD_REQUEST
    else:
        http = status.HTTP_422_UNPROCESSABLE_CONTENT
    return JSONResponse({"detail": message, "code": code}, status_code=http)


@router.post(
    "/v1/videos",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=UploadOut,
    openapi_extra={"requestBody": _BODY},
    responses={
        400: {"description": "Empty body"},
        402: {"description": "The plan's analyses for this month are used up"},
        413: {"description": "Larger than the upload cap"},
        415: {"description": "Not a supported video file"},
        422: {"description": "A video, but unreadable or outside the duration or size caps"},
    },
)
async def upload_video(
    request: Request,
    principal: PrincipalDep,
    db: DbDep,
    filename: Annotated[str, Query(min_length=1, max_length=255)],
) -> UploadOut | JSONResponse:
    await enforce(db, "upload", str(principal.workspace_id))
    try:
        # Cheap early answer so an over-quota creator does not send 200 MB first. The binding
        # check runs again, under a lock, when the job is queued.
        await run_in_threadpool(quota.check, db.engine, principal.workspace_id, "analyses")
    except QuotaExceeded as exc:
        raise quota_refused(exc) from exc
    name = clean_filename(filename)
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        return _reject("bad_extension", f"Only {allowed} files are accepted.")
    limits = db.settings.media_limits()
    too_big = f"Videos up to {db.settings.max_upload_mb} MB are accepted."
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > limits.max_bytes:
        return _reject("too_large", too_big)

    tmp = Path(tempfile.mkdtemp(prefix="hooklab-upload-"))
    try:
        path = tmp / f"upload{ext}"
        hasher = hashlib.sha256()
        size = 0
        with path.open("wb") as out:
            async for chunk in request.stream():
                size += len(chunk)
                if size > limits.max_bytes:
                    return _reject("too_large", too_big)
                hasher.update(chunk)
                out.write(chunk)
        if size == 0:
            return _reject("empty", "The upload is empty.")
        try:
            _, info = await run_in_threadpool(validate_upload, path, limits)
        except UploadRejected as exc:
            return _reject(exc.code, str(exc))
        sha = hasher.hexdigest()
        key = video_key(sha, ext)

        def store() -> tuple[uuid.UUID, bool, uuid.UUID]:
            if not db.storage.exists(key):
                db.storage.put_file(key, path)
            video_id, created = repo.upsert_video(
                db.engine,
                principal.workspace_id,
                sha256=sha,
                filename=name,
                size_bytes=size,
                duration_s=info.duration_s,
                storage_key=key,
            )
            done = (
                None
                if created
                else repo.finished_analysis(db.engine, principal.workspace_id, video_id)
            )
            if done is not None:
                return video_id, created, done  # already analysed: costs no analysis
            return video_id, created, db.queue.enqueue_analysis(principal.workspace_id, video_id)

        try:
            video_id, created, job_id = await run_in_threadpool(store)
        except QuotaExceeded as exc:
            raise quota_refused(exc) from exc
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return UploadOut(
        video_id=video_id,
        job_id=job_id,
        reused_video=not created,
        job_url=f"/v1/jobs/{job_id}",
        events_url=f"/v1/jobs/{job_id}/events",
    )


@router.get("/v1/videos/{video_id}")
async def get_video(video_id: uuid.UUID, principal: PrincipalDep, db: DbDep) -> VideoOut:
    video = await run_in_threadpool(repo.get_video, db.engine, principal.workspace_id, video_id)
    if video is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such video.")
    return VideoOut(
        id=video.id,
        filename=video.filename,
        sha256=video.sha256,
        size_bytes=video.size_bytes,
        duration_s=video.duration_s,
        created_at=video.created_at,
    )


@router.get(
    "/v1/videos/{video_id}/file",
    response_class=FileResponse,
    description="The uploaded file itself, for the report player. Supports HTTP Range requests.",
)
async def get_video_file(video_id: uuid.UUID, principal: PrincipalDep, db: DbDep) -> FileResponse:
    video = await run_in_threadpool(repo.get_video, db.engine, principal.workspace_id, video_id)
    if video is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such video.")
    try:
        with db.storage.local_path(video.storage_key) as path:
            local = path
    except StorageError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "The video file is gone.") from None
    return FileResponse(
        local,
        media_type=_MEDIA_TYPES.get(local.suffix.lower(), "application/octet-stream"),
        content_disposition_type="inline",
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
    )
