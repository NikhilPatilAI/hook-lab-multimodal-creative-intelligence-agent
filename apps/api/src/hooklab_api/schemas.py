"""Request and response bodies of the HTTP API."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from hooklab_core.agent.grounding import Diagnosis
from hooklab_core.report import Report
from hooklab_core.scoring import ScoreResult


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
    status: Literal["queued", "running", "succeeded", "failed", "dead", "cancelled"]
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


# Agent runs and chat (M8).


class AnalysisStartIn(BaseModel):
    wants_covers: bool = False
    wants_rewrite: bool = False


class ResumeIn(BaseModel):
    """The creator's reply to an interrupt: an answer to a question, or an approval."""

    answer: str | None = Field(default=None, max_length=1000)
    approved: bool | None = None


class ChatIn(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    thread_id: uuid.UUID | None = Field(
        default=None, description="Continue this chat; leave out to start a new one."
    )


class InterruptOut(BaseModel):
    type: Literal["question", "approval"]
    question: str | None = None
    message: str | None = None
    tool: str | None = None
    est_cost_inr: float | None = None


class ChatTurnOut(BaseModel):
    question: str
    answer: str
    evidence_ids: list[str]
    source: Literal["llm", "template"] = Field(
        description="template: written by code from the evidence (no language model)."
    )


class AnalysisResultOut(BaseModel):
    score: ScoreResult = Field(description="Copied from the trained model's output, never an LLM.")
    diagnosis: Diagnosis
    diagnosis_source: Literal["llm", "template"]
    route: str
    context: str | None
    surgeon: dict[str, Any] | None
    rewrite: dict[str, Any] | None
    covers: dict[str, Any] | None
    limitations: list[str]


class TraceEventOut(BaseModel):
    """One step of a run, for the trace panel. Prompts and tool arguments are not included."""

    kind: str
    node: str | None = None
    task: str | None = None
    tool: str | None = None
    status: str | None = None
    summary: str | None = None
    error: str | None = None
    violation: str | None = None
    model: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_inr: float | None = None
    cached: bool | None = None
    replayed: bool | None = None
    duration_ms: int | None = None
    attempt: int | None = None
    to: str | None = None
    reason: str | None = None
    question: str | None = None
    approved: bool | None = None
    answered: bool | None = None


class AgentRunOut(BaseModel):
    thread_id: uuid.UUID
    report_id: uuid.UUID
    kind: Literal["analyze", "chat"]
    status: Literal["done", "interrupted"]
    interrupt: InterruptOut | None
    analysis: AnalysisResultOut | None
    turns: list[ChatTurnOut]
    trace: list[TraceEventOut]
    cost_inr: float = Field(description="LLM spend of this run so far, from the call ledger.")


class AgentThreadOut(BaseModel):
    id: uuid.UUID
    report_id: uuid.UUID
    kind: Literal["analyze", "chat"]
    status: Literal["running", "interrupted", "done", "failed"]
    created_at: datetime
    updated_at: datetime


# API keys for MCP clients.


class ApiKeyIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class ApiKeyOut(BaseModel):
    id: uuid.UUID
    name: str
    prefix: str
    created_at: datetime
    last_used_at: datetime | None


class ApiKeyCreatedOut(ApiKeyOut):
    key: str = Field(description="Shown once. Hook Lab stores only its hash.")


class PlanOut(BaseModel):
    name: Literal["free", "creator", "agency"]
    label: str
    price_inr: int
    analyses_per_month: int
    surgeon_runs_per_month: int


class MeterOut(BaseModel):
    metric: Literal["analyses", "surgeon_runs"]
    used: int
    limit: int


class PreviewOut(BaseModel):
    kind: Literal["agent", "chat", "script"]
    median_inr: float | None = Field(
        description="Median rupee cost of this kind of run over 30 days; null below 5 runs."
    )
    runs: int
    cap_inr: float


class UsageOut(BaseModel):
    plan: PlanOut
    period_start: datetime
    period_end: datetime
    meters: list[MeterOut]
    llm_spent_inr: float
    llm_cap_inr: float
    llm_by_task: dict[str, float]
    analysis_api_inr: float = Field(
        description="Paid API cost of one analysis (measured: CPU only, no API call)."
    )
    previews: list[PreviewOut]
    plans: list[PlanOut]
    payments_live: bool
    stub_grants: bool


class CheckoutIn(BaseModel):
    plan: Literal["creator", "agency"]


class OrderOut(BaseModel):
    provider: str
    order_id: str
    plan: str
    amount_inr: float
    live: bool
    message: str


class ConfirmIn(BaseModel):
    order_id: str = Field(min_length=1, max_length=80)


class CancelOut(BaseModel):
    job_id: uuid.UUID
    status: str


class ShareLinkOut(BaseModel):
    id: uuid.UUID
    report_id: uuid.UUID
    created_at: datetime
    revoked_at: datetime | None


class ShareLinkCreatedOut(ShareLinkOut):
    token: str = Field(description="Shown once. The public page is /s/{token}.")
    path: str


class MomentOut(BaseModel):
    label: str
    t: float | None
    detail: str


class PublicReportOut(BaseModel):
    created_at: datetime
    score_status: Literal["ok", "unavailable"]
    model_version: str | None
    value: float | None
    value_kind: Literal["hold_rate", "percentile"]
    interval_90: tuple[float, float] | None
    out_of_distribution: bool | None
    reason: str
    duration_s: float
    dead_windows: int
    moments: list[MomentOut]
    timings: list[MomentOut]


class DeleteAccountIn(BaseModel):
    password: str = Field(min_length=1, max_length=1024)
    confirm: Literal["delete my account"]


class DeletedOut(BaseModel):
    workspaces: int
    videos: int
    files: int
    kept_shared_workspaces: int


class ChecklistItemOut(BaseModel):
    rule: str
    label: str
    passes: bool | None = Field(description="None when the signal could not be measured.")
    shown: bool = Field(description="True when the measured link's 95% interval excludes zero.")
    diff_points: float | None = Field(description="Difference in mean Hook Rank, out of 100.")
    ci_low_points: float | None
    ci_high_points: float | None


class HookTypeOut(BaseModel):
    """One of this hook's types (question, number, ...) and how hooks of that type rank in the
    labelled library. Means are None when too few library hooks have the type."""

    type: str
    label: str
    library_hooks: int = Field(description="Library hooks of this type.")
    mean_points: float | None = Field(description="Their mean Hook Rank, out of 100.")
    mean_ci_low_points: float | None
    mean_ci_high_points: float | None
    diff_points: float | None = Field(description="Mean minus the other hooks' mean, out of 100.")
    ci_low_points: float | None
    ci_high_points: float | None
    shown: bool = Field(description="True when the difference's 95% interval excludes zero.")


class ChecklistOut(BaseModel):
    """Measured on the labelled hook library (SnapUGC, a rank among Spotlight videos): observed
    links, not causes."""

    status: Literal["ok", "unavailable"]
    items: list[ChecklistItemOut]
    hook_types: list[HookTypeOut] = Field(
        default_factory=list, description="This hook's types (make eval-hook-types)."
    )


# Prediction Ledger and Hook Arena (M12).


class ConnectionOut(BaseModel):
    channel_id: str
    channel_title: str
    connected_at: datetime


class LedgerEntryOut(BaseModel):
    id: uuid.UUID
    report_id: uuid.UUID
    youtube_video_id: str
    title: str
    published_at: datetime
    duration_s: float
    predicted_rank: float | None = Field(description="Hook Rank out of 100 (ADR 0010).")
    predicted_low: float | None
    predicted_high: float | None
    model_version: str | None
    pre_registered: bool = Field(description="The report was made before the Short was posted.")
    retention_status: Literal[
        "pending", "ok", "not_enough_views", "too_short", "not_connected", "error"
    ]
    watch_ratio_5s: float | None = Field(
        description="YouTube's audienceWatchRatio at 5 s; above 1 when viewers replay."
    )
    relative_retention_5s: float | None
    views: int | None
    likes: int | None
    comments: int | None
    counts_source: Literal["youtube", "monid"] | None
    fetched_at: datetime | None


class CorrelationOut(BaseModel):
    status: Literal["ok", "not_enough", "no_variation"]
    n: int
    rho: float | None
    ci_low: float | None
    ci_high: float | None


class LedgerCalibrationOut(BaseModel):
    retention: CorrelationOut
    views: CorrelationOut
    half_width: float | None = Field(
        description="Approximate 95% interval half width of rho at this n (a plan, not a result)."
    )
    posts_for_0_2: int
    excluded_after_posting: int
    min_points: int


class OutlierOut(BaseModel):
    entry_id: uuid.UUID
    title: str
    watch_ratio_5s: float
    robust_z: float


class OwnOutliersOut(BaseModel):
    """The creator's own outliers by watch ratio at 5 s (median and MAD of their own Shorts)."""

    status: Literal["ok", "not_enough_posts"]
    n: int
    needed: int
    median: float | None
    threshold: float
    above: list[OutlierOut]
    below: list[OutlierOut]


class LedgerOut(BaseModel):
    google_ready: bool
    google_reason: str | None
    monid_ready: bool
    connection: ConnectionOut | None
    handle: str | None
    entries: list[LedgerEntryOut]
    calibration: LedgerCalibrationOut
    outliers: OwnOutliersOut


class ConnectOut(BaseModel):
    url: str


class HandleIn(BaseModel):
    handle: str = Field(min_length=2, max_length=64)


class ShortOut(BaseModel):
    video_id: str
    title: str
    published_at: datetime | None
    duration_s: float | None
    views: int | None
    likes: int | None
    comments: int | None
    linked_entry: uuid.UUID | None
    suggested_reports: list[uuid.UUID]


class ShortsOut(BaseModel):
    source: Literal["youtube", "monid", "none"]
    note: str | None
    shorts: list[ShortOut]


class LinkIn(BaseModel):
    report_id: uuid.UUID
    video_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class PollIn(BaseModel):
    kind: Literal["surgeon", "script"]
    run_id: uuid.UUID
    title: str | None = Field(default=None, max_length=120)


class PollItemOut(BaseModel):
    index: int
    role: Literal["original", "variant", "rewrite"]
    label: str
    text: str | None
    proven: bool = Field(description="Hook Lab's model proved this edit before people voted.")
    model_score: float | None


class PollOut(BaseModel):
    id: uuid.UUID
    kind: Literal["surgeon", "script"]
    title: str
    source_id: uuid.UUID
    items: list[PollItemOut]
    created_at: datetime
    closed_at: datetime | None
    votes: int
    voters: int


class PollCreatedOut(PollOut):
    token: str = Field(description="Shown once; Hook Lab keeps only its hash.")
    path: str


class BeatOut(BaseModel):
    item: int
    chance: float = Field(description="Bradley-Terry chance to beat the original.")
    ci_low: float | None
    ci_high: float | None
    votes: int


class PollResultsOut(BaseModel):
    poll: PollOut
    strengths: list[float]
    beat_original: list[BeatOut]
    votes: int
    skips: int
    voters: int
    alpha: float | None = Field(description="Krippendorff's alpha (nominal) over compared pairs.")
    alpha_units: int
    votes_needed_60_40: int
    min_voters: int = Field(
        description="People who must compare an item with the original before it gets a result."
    )


class PublicPollItemOut(BaseModel):
    index: int
    kind: Literal["video", "text"]
    text: str | None


class PairOut(BaseModel):
    left: int
    right: int


class PublicPollOut(BaseModel):
    kind: Literal["surgeon", "script"]
    open: bool
    items: list[PublicPollItemOut]
    pair: PairOut | None = Field(description="The next pair for this voter; None when done.")


class VoteIn(BaseModel):
    left: int = Field(ge=0, le=20)
    right: int = Field(ge=0, le=20)
    winner: int | None = Field(default=None, ge=0, le=20, description="None to skip the pair.")
