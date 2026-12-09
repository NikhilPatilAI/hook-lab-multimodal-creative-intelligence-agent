"""Hook X-Ray reports."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException, status
from fastapi.concurrency import run_in_threadpool

from hooklab_api.security import PrincipalDep
from hooklab_api.state import DbDep
from hooklab_core.db import repo
from hooklab_core.report import Report

router = APIRouter(tags=["reports"])


@router.get("/v1/reports/{report_id}")
async def get_report(report_id: uuid.UUID, principal: PrincipalDep, db: DbDep) -> Report:
    payload = await run_in_threadpool(repo.get_report, db.engine, principal.workspace_id, report_id)
    if payload is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such report.")
    return Report.model_validate(payload)
