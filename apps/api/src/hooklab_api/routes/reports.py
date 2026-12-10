"""Hook X-Ray reports."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException, status
from fastapi.concurrency import run_in_threadpool

from hooklab_api.schemas import ReportOut, ReportSummaryOut
from hooklab_api.security import PrincipalDep
from hooklab_api.state import DbDep
from hooklab_core.db import repo
from hooklab_core.report import Report

router = APIRouter(tags=["reports"])


@router.get("/v1/reports")
async def list_reports(principal: PrincipalDep, db: DbDep) -> list[ReportSummaryOut]:
    rows = await run_in_threadpool(repo.list_reports, db.engine, principal.workspace_id)
    return [
        ReportSummaryOut(
            id=row.id,
            video_id=row.video_id,
            filename=row.filename,
            duration_s=row.duration_s,
            created_at=row.created_at,
            score_status=row.score_status,
            dead_windows=row.dead_windows,
        )
        for row in rows
    ]


@router.get("/v1/reports/{report_id}")
async def get_report(report_id: uuid.UUID, principal: PrincipalDep, db: DbDep) -> ReportOut:
    row = await run_in_threadpool(repo.get_report, db.engine, principal.workspace_id, report_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such report.")
    return ReportOut(
        id=row.id,
        video_id=row.video_id,
        job_id=row.job_id,
        created_at=row.created_at,
        report=Report.model_validate(row.payload),
    )
