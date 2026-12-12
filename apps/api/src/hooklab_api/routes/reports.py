"""Hook X-Ray reports."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException, status
from fastapi.concurrency import run_in_threadpool

from hooklab_api.schemas import (
    ChecklistItemOut,
    ChecklistOut,
    HookTypeOut,
    ReportOut,
    ReportSummaryOut,
)
from hooklab_api.security import PrincipalDep
from hooklab_api.state import DbDep
from hooklab_core import checklist, hook_types
from hooklab_core.db import repo
from hooklab_core.report import Report
from hooklab_core.retrieval.build import MIN_OCR_CONFIDENCE
from hooklab_core.retrieval.examples import hook_features, query_text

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
    labelled library (make eval-checklist), and the video's hook types with how each type ranks
    there (make eval-hook-types). Observed, not causal."""
    row = await run_in_threadpool(repo.get_report, db.engine, principal.workspace_id, report_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such report.")
    measured = checklist.load()
    if measured is None:
        return ChecklistOut(status="unavailable", items=[])
    timeline = Report.model_validate(row.payload).timeline
    features = hook_features(timeline).model_dump()
    items = checklist.for_features(features, measured)
    types_measured = hook_types.load()
    readable = [line for line in timeline.ocr if line.confidence >= MIN_OCR_CONFIDENCE]
    hook = query_text(timeline.model_copy(update={"ocr": readable}))
    types = (
        hook_types.for_text(hook, types_measured)
        if types_measured is not None and hook is not None
        else []
    )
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
        hook_types=[
            HookTypeOut(
                type=t.type,
                label=t.label,
                library_hooks=t.n_with,
                mean_points=_points(t.mean_with),
                mean_ci_low_points=_points(t.mean_ci_low),
                mean_ci_high_points=_points(t.mean_ci_high),
                diff_points=_points(t.diff),
                ci_low_points=_points(t.ci_low),
                ci_high_points=_points(t.ci_high),
                shown=t.shown,
            )
            for t in types
        ],
    )


def _points(value: float | None) -> float | None:
    return None if value is None else round(value * 100, 1)
