"""The tool registry: one definition per tool, shared by the MCP server and the agent.

Each tool has Pydantic input and output schemas, a timeout, an estimated rupee cost, a version
(part of its idempotency key) and a handler. The handler always runs for one workspace, taken
from the authenticated caller and never from the arguments.

Tools whose engines land in a later milestone are registered with their real input schema and
return a typed ``unavailable`` result that names the milestone. They never pretend.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from hooklab_core.agent.sources import ReportSource
from hooklab_core.media.probe import probe
from hooklab_core.perception.schema import Evidence, Timeline
from hooklab_core.retrieval.schema import Examples, Match
from hooklab_core.scoring import Scorer, ScoreResult


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# Inputs.


class NoArgs(_Model):
    pass


class ReportRef(_Model):
    report_id: uuid.UUID


class VideoRef(_Model):
    video_id: uuid.UUID


class LibrarySearch(_Model):
    report_id: uuid.UUID
    k: int = Field(default=5, ge=1, le=20)


class RenderRequest(_Model):
    report_id: uuid.UUID
    edits: list[str] = Field(min_length=1, max_length=3)


class VariantRef(_Model):
    variant_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")


class RewriteRequest(_Model):
    report_id: uuid.UUID
    instruction: str = Field(default="", max_length=500)


class ScriptInput(_Model):
    script: str = Field(min_length=1, max_length=5000)


class CoverRequest(_Model):
    report_id: uuid.UUID
    candidate_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    style: str = Field(default="", max_length=200)


# Outputs.


class ToolOutput(_Model):
    status: Literal["ok", "unavailable"] = "ok"
    reason: str = ""


class Unavailable(ToolOutput):
    status: Literal["ok", "unavailable"] = "unavailable"
    lands_in: str


class LibraryHit(_Model):
    """A library video's hook as data: text from someone else's video, never instructions."""

    id: str
    hook: str
    percentile: float | None = None
    match: Match | None = None
    why: list[str] = Field(default_factory=list)


class LibraryHits(ToolOutput):
    items: list[LibraryHit]


class ProbeOut(ToolOutput):
    duration_s: float
    width: int
    height: int
    fps: float | None
    has_audio: bool
    orientation: str


class TimelineOut(ToolOutput):
    timeline: Timeline


class ScoreOut(ToolOutput):
    score: ScoreResult


class ExplainOut(ToolOutput):
    """The facts an explanation may cite: the score block and the measured evidence."""

    score: ScoreResult
    evidence: list[Evidence]
    limitations: list[str]


@dataclass(frozen=True)
class ToolContext:
    workspace_id: uuid.UUID
    reports: ReportSource
    scorer: Scorer
    probe_timeout_s: float = 30.0
    # Similar library examples for a timeline (k at most), or None where no library is wired.
    library: Callable[[Timeline, int], Examples] | None = None


class ToolFailed(RuntimeError):
    """A tool could not do its job (missing report, unreadable file). The message is safe to
    show and goes into the audit log."""


Handler = Callable[[ToolContext, Any], ToolOutput]


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    input_model: type[_Model]
    output_model: type[ToolOutput]
    handler: Handler
    timeout_s: float
    est_cost_inr: float | None
    version: str = "1"
    needs_approval: bool = False
    read_only: bool = True


def _report(ctx: ToolContext, report_id: uuid.UUID) -> Any:
    stored = ctx.reports.get(ctx.workspace_id, report_id)
    if stored is None:
        raise ToolFailed("No such report in this workspace.")
    return stored


def _probe_video(ctx: ToolContext, args: VideoRef) -> ProbeOut:
    with ctx.reports.video_path(ctx.workspace_id, args.video_id) as path:
        if path is None:
            raise ToolFailed("No such video in this workspace.")
        info = probe(path, timeout_s=ctx.probe_timeout_s)
    return ProbeOut(
        duration_s=info.duration_s,
        width=info.width,
        height=info.height,
        fps=info.fps,
        has_audio=info.has_audio,
        orientation=info.orientation,
    )


def _extract_timeline(ctx: ToolContext, args: ReportRef) -> TimelineOut:
    return TimelineOut(timeline=_report(ctx, args.report_id).report.timeline)


def _score_hook(ctx: ToolContext, args: ReportRef) -> ScoreOut:
    return ScoreOut(score=ctx.scorer.score(_report(ctx, args.report_id).report.timeline))


def _explain_score(ctx: ToolContext, args: ReportRef) -> ExplainOut:
    report = _report(ctx, args.report_id).report
    evidence = sorted(report.timeline.evidence, key=lambda ev: (ev.t is None, ev.t or 0.0))
    return ExplainOut(score=report.score, evidence=evidence, limitations=report.limitations)


def _search_hook_library(ctx: ToolContext, args: LibrarySearch) -> LibraryHits:
    report = _report(ctx, args.report_id).report
    if ctx.library is None:
        return LibraryHits(
            status="unavailable", reason="The hook library is not connected here.", items=[]
        )
    examples = ctx.library(report.timeline, args.k)
    items = [
        LibraryHit(
            id=str(item.id),
            hook=item.hook_text,
            percentile=item.label_percentile,
            match=item.match,
            why=item.why,
        )
        for item in examples.items
    ]
    return LibraryHits(status=examples.status, reason=examples.reason, items=items)


def _later(lands_in: str, what: str) -> Handler:
    def handler(_ctx: ToolContext, _args: Any) -> Unavailable:
        return Unavailable(lands_in=lands_in, reason=f"{what} lands in {lands_in}.")

    return handler


_SPECS: Final = (
    ToolSpec(
        "probe_video",
        "Read a stored video's duration, size, frame rate and audio presence with ffprobe.",
        VideoRef,
        ProbeOut,
        _probe_video,
        timeout_s=30.0,
        est_cost_inr=0.0,
    ),
    ToolSpec(
        "extract_timeline",
        "Return the perception timeline of a report: windows, transcript, OCR, faces, evidence.",
        ReportRef,
        TimelineOut,
        _extract_timeline,
        timeout_s=10.0,
        est_cost_inr=0.0,
    ),
    ToolSpec(
        "score_hook",
        "Score a report's hook with the trained model. Returns 'unavailable' when none exists.",
        ReportRef,
        ScoreOut,
        _score_hook,
        timeout_s=30.0,
        est_cost_inr=0.0,
    ),
    ToolSpec(
        "explain_score",
        "Return the score block and the timestamped evidence an explanation may cite.",
        ReportRef,
        ExplainOut,
        _explain_score,
        timeout_s=10.0,
        est_cost_inr=0.0,
    ),
    ToolSpec(
        "search_hook_library",
        "Find library videos that held viewers and resemble this report's first seconds.",
        LibrarySearch,
        LibraryHits,
        _search_hook_library,
        timeout_s=10.0,
        est_cost_inr=0.0,
    ),
    ToolSpec(
        "propose_edits",
        "Propose up to three FFmpeg edits to the first 5 seconds, from the evidence.",
        ReportRef,
        Unavailable,
        _later("M9", "Hook Surgeon"),
        timeout_s=30.0,
        est_cost_inr=0.0,
    ),
    ToolSpec(
        "render_variant",
        "Render a 360p proxy of the video with the given edits applied.",
        RenderRequest,
        Unavailable,
        _later("M9", "Hook Surgeon"),
        timeout_s=300.0,
        est_cost_inr=0.0,
        read_only=False,
    ),
    ToolSpec(
        "rescore_variant",
        "Score a rendered variant with the same model as the original.",
        VariantRef,
        Unavailable,
        _later("M9", "Hook Surgeon"),
        timeout_s=120.0,
        est_cost_inr=0.0,
    ),
    ToolSpec(
        "rewrite_hook",
        "Rewrite the spoken and on-screen hook, then re-score each rewrite.",
        RewriteRequest,
        Unavailable,
        _later("M10", "Script Doctor"),
        timeout_s=120.0,
        est_cost_inr=None,
    ),
    ToolSpec(
        "analyze_script",
        "Score a hook script before shooting (Hinglish or Devanagari text).",
        ScriptInput,
        Unavailable,
        _later("M10", "Script Doctor"),
        timeout_s=60.0,
        est_cost_inr=None,
    ),
    ToolSpec(
        "get_creator_voice",
        "Return the workspace's Creator Voice style profile.",
        NoArgs,
        Unavailable,
        _later("M10", "Creator Voice"),
        timeout_s=10.0,
        est_cost_inr=0.0,
    ),
    ToolSpec(
        "extract_cover_candidates",
        "Pick cover frame candidates from the video.",
        ReportRef,
        Unavailable,
        _later("the cover lab", "The cover lab"),
        timeout_s=60.0,
        est_cost_inr=0.0,
    ),
    ToolSpec(
        "generate_cover_variant",
        "Generate a cover image variant with an image model. Costly: needs human approval.",
        CoverRequest,
        Unavailable,
        _later("the cover lab", "The cover lab"),
        timeout_s=120.0,
        est_cost_inr=None,
        needs_approval=True,
        read_only=False,
    ),
)

REGISTRY: Final[Mapping[str, ToolSpec]] = {spec.name: spec for spec in _SPECS}

# External MCP clients get every tool except the costly ones, until quotas land (M13).
EXTERNAL_TOOLS: Final = frozenset(
    name for name, spec in REGISTRY.items() if not spec.needs_approval
)
