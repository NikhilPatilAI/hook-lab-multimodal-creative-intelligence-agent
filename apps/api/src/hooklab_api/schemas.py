"""Request and response bodies of the HTTP API."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from hooklab_core.report import Report


class SignupIn(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=1024)
    workspace_name: str = Field(default="My workspace", min_length=1, max_length=80)


class LoginIn(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=1024)


class TokenOut(BaseModel):
    token: str = Field(description="Bearer token. Shown once; Hook Lab stores only its hash.")
    user_id: uuid.UUID
    workspace_id: uuid.UUID
    expires_in_days: int


class MeOut(BaseModel):
    user_id: uuid.UUID
    workspace_id: uuid.UUID


class UploadOut(BaseModel):
    video_id: uuid.UUID
    job_id: uuid.UUID
    reused_video: bool = Field(description="True when this workspace already had this exact file.")
    job_url: str
    events_url: str


class VideoOut(BaseModel):
    id: uuid.UUID
    filename: str
    sha256: str
    size_bytes: int
    duration_s: float
    created_at: datetime


class JobOut(BaseModel):
    id: uuid.UUID
    video_id: uuid.UUID
    kind: str
    status: Literal["queued", "running", "succeeded", "failed", "dead"]
    attempts: int
    max_attempts: int
    error: str | None
    report_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class StageEventOut(BaseModel):
    stage: str
    status: str
    detail: str
    at: datetime


class DoneEventOut(BaseModel):
    status: str
    report_id: uuid.UUID | None
    error: str | None


class Problem(BaseModel):
    detail: str
    code: str | None = None


class ReportOut(BaseModel):
    id: uuid.UUID
    video_id: uuid.UUID
    job_id: uuid.UUID
    created_at: datetime
    report: Report


class ReportSummaryOut(BaseModel):
    id: uuid.UUID
    video_id: uuid.UUID
    filename: str
    duration_s: float
    created_at: datetime
    score_status: str
    dead_windows: int = Field(description="Half second windows in the first 5 s with nothing on.")
