"""Run Hook Surgeon on one video: render the original and every candidate variant as 360p proxies
cut to one length, perceive and score each with the same trained models, and recommend a variant
only when its gain is proven (``gain.recommendable``). The LLM never touches a number here: at most
it supplies the hook line that one edit draws."""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from hooklab_core.perception.pipeline import Engines, perceive
from hooklab_core.perception.schema import Timeline
from hooklab_core.scoring import Scorer, ScoreResult
from hooklab_core.surgeon.edits import (
    COLD_PHRASE_MAX_CHARS,
    LABELS,
    Edit,
    candidates,
    compare_length,
    default_hook_line,
    locate_phrase,
)
from hooklab_core.surgeon.gain import gain, recommendable
from hooklab_core.surgeon.render import render
from hooklab_core.surgeon.search import Outcome, beam_search

Progress = Callable[[str, str], None]


class GainOut(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    mean: float
    low: float
    high: float


class VariantOut(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    edits: list[Edit]
    labels: list[str]
    descriptions: list[str]
    score: float | None
    gain: GainOut | None
    out_of_distribution: bool | None
    proven: bool
    error: str | None = None
    file: str | None = None


class OriginalOut(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    score: float | None
    interval_90: tuple[float, float] | None
    file: str | None


class ColdOpenOut(BaseModel):
    """The moment the creator asked to open on, and where its words were heard (None when the
    transcript does not have them after the opening 3 s; the most salient moment is used)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    phrase: str
    matched: str | None = None
    start_s: float | None = None


def cold_open_for(timeline: Timeline, phrase: str | None) -> ColdOpenOut | None:
    """Locate the creator's named moment, or ``None`` when they did not name one."""
    text = " ".join((phrase or "").split())[:COLD_PHRASE_MAX_CHARS]
    if not text:
        return None
    found = locate_phrase(timeline, text)
    if found is None:
        return ColdOpenOut(phrase=text)
    return ColdOpenOut(phrase=text, matched=found.matched, start_s=found.start_s)


class SurgeonReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    version: Literal["surgeon-1"] = "surgeon-1"
    status: Literal["ok", "unavailable"]
    reason: str
    model_version: str | None = None
    compare_length_s: float | None = None
    noise_margin: float = Field(ge=0.0)
    hook_line: str | None = None
    cold_open: ColdOpenOut | None = None
    original: OriginalOut | None = None
    variants: list[VariantOut] = Field(default_factory=list)
    recommended: str | None = None
    elapsed_s: float = 0.0


def _unavailable(reason: str, margin: float) -> SurgeonReport:
    return SurgeonReport(status="unavailable", reason=reason, noise_margin=margin)


def _members(scorer: Scorer) -> Callable[[Timeline], list[float]] | None:
    fn = getattr(scorer, "member_scores", None)
    return fn if callable(fn) else None


def _value(result: ScoreResult) -> float | None:
    return result.percentile if result.percentile is not None else result.hold_rate_5s


def run_surgeon(
    src: Path,
    timeline: Timeline,
    *,
    engines: Engines,
    scorer: Scorer,
    workdir: Path,
    margin: float,
    settings: Any = None,
    hook_line: str | None = None,
    cold_open_phrase: str | None = None,
    cache: object | None = None,
    progress: Progress | None = None,
) -> SurgeonReport:
    """Search edits for ``src`` (whose full-resolution timeline is ``timeline``). Proxies are
    written to ``workdir``; the report names them by file name."""
    started = time.perf_counter()
    notify = progress or (lambda _stage, _status: None)
    members = _members(scorer)
    if members is None:
        return _unavailable(
            "Hook Surgeon needs a trained score model to prove each edit; none is installed.",
            margin,
        )
    length = compare_length(timeline.video.duration_s)
    if length is None:
        return _unavailable(
            "This video is too short to compare edits fairly: every variant is scored at the "
            "same length past the first 5 seconds, which needs at least 7.5 seconds of video.",
            margin,
        )
    line = hook_line or default_hook_line(timeline)
    named = cold_open_for(timeline, cold_open_phrase)
    workdir.mkdir(parents=True, exist_ok=True)

    def score_file(path: Path) -> tuple[list[float], ScoreResult]:
        tl = perceive(path, settings=settings, engines=engines, cache=cache)
        return members(tl), scorer.score(tl)

    notify("original", "Rendering a preview of your original")
    original_file = render(src, (), timeline, workdir / "original.mp4", proxy=True, length_s=length)
    base_members, base_result = score_file(original_file)
    if base_result.status != "ok":
        return _unavailable(base_result.reason, margin)
    counter = {"n": 0}

    def evaluate(edits: tuple[Edit, ...]) -> Outcome:
        counter["n"] += 1
        name = f"v{counter['n']}.mp4"
        notify(
            "variant",
            f"Trying edit {counter['n']}: " + " + ".join(LABELS[e.kind] for e in edits),
        )
        try:
            path = render(src, edits, timeline, workdir / name, proxy=True, length_s=length)
            var_members, result = score_file(path)
            g = gain(base_members, var_members, margin=margin)
        except Exception as exc:  # one broken variant must not end the search
            return Outcome(edits=edits, gain=None, out_of_distribution=None, error=str(exc)[:300])
        return Outcome(
            edits=edits,
            gain=g,
            out_of_distribution=result.out_of_distribution,
            score=_value(result),
            artifact=name,
        )

    moment = named.start_s if named is not None else None
    outcomes = beam_search(candidates(timeline, hook_line=line, cold_open_at=moment), evaluate)
    variants = _variants(outcomes)
    best = next((v.id for v in variants if v.proven), None)
    return SurgeonReport(
        status="ok",
        reason=(
            "An edit is recommended only when every ensemble member scores it higher than the "
            "original by more than the measured noise, and the result is in distribution. "
            "Predicted, not guaranteed."
        ),
        model_version=base_result.model_version,
        compare_length_s=length,
        noise_margin=margin,
        hook_line=line,
        cold_open=named,
        original=OriginalOut(
            score=_value(base_result),
            interval_90=base_result.interval_90,
            file=original_file.name,
        ),
        variants=variants,
        recommended=best,
        elapsed_s=round(time.perf_counter() - started, 1),
    )


def _variants(outcomes: Sequence[Outcome]) -> list[VariantOut]:
    out: list[VariantOut] = []
    for i, o in enumerate(outcomes, start=1):
        out.append(
            VariantOut(
                id=f"var{i}",
                edits=list(o.edits),
                labels=[LABELS[e.kind] for e in o.edits],
                descriptions=[e.describe() for e in o.edits],
                score=None if o.score is None else round(o.score, 1),
                gain=None
                if o.gain is None
                else GainOut(
                    mean=round(o.gain.mean, 2), low=round(o.gain.low, 2), high=round(o.gain.high, 2)
                ),
                out_of_distribution=o.out_of_distribution,
                proven=recommendable(o.gain, out_of_distribution=o.out_of_distribution),
                error=o.error,
                file=o.artifact,
            )
        )
    return out
