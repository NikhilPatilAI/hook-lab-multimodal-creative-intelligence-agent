"""Hook X-Ray reports."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException, status
from fastapi.concurrency import run_in_threadpool

from hooklab_api.schemas import ChecklistItemOut, ChecklistOut, ReportOut, ReportSummaryOut
from hooklab_api.security import PrincipalDep
from hooklab_api.state import DbDep
from hooklab_core import checklist
from hooklab_core.db import repo
from hooklab_core.report import Report
from hooklab_core.retrieval.examples import hook_features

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


@router.get("/v1/reports/{report_id}/checklist")
async def get_checklist(report_id: uuid.UUID, principal: PrincipalDep, db: DbDep) -> ChecklistOut:
    """The six hook rules for this video, each with its measured link to Hook Rank in the
    labelled library (make eval-checklist). Observed, not causal."""
    row = await run_in_threadpool(repo.get_report, db.engine, principal.workspace_id, report_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such report.")
    measured = checklist.load()
    if measured is None:
        return ChecklistOut(status="unavailable", items=[])
    features = hook_features(Report.model_validate(row.payload).timeline).model_dump()
    items = checklist.for_features(features, measured)
    return ChecklistOut(
        status="ok",
        items=[
            ChecklistItemOut(
                rule=i.rule,
                label=i.label,
                passes=i.passes,
                shown=i.shown,
                diff_points=None if i.diff is None else round(i.diff * 100, 1),
                ci_low_points=None if i.ci_low is None else round(i.ci_low * 100, 1),
                ci_high_points=None if i.ci_high is None else round(i.ci_high * 100, 1),
            )
            for i in items
        ],
    )
