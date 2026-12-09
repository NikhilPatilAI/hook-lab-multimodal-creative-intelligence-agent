"""Assemble stage outputs into the timeline: window flags, dead windows and evidence chips.

Pure functions, no I/O: property tested with Hypothesis.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final

from hooklab_core.perception.schema import (
    AudioResult,
    Evidence,
    EvidenceKind,
    KeyframeResult,
    StageRun,
    Timeline,
    Transcript,
    VideoInfo,
    VisualResult,
    Window,
)
from hooklab_core.perception.windows import HOOK_HORIZON_S, WINDOW_S, window_grid

# Below this mean frame to frame change (fraction of full scale) a window counts as visually still.
# Heuristic chosen on the synthetic fixtures; M3 checks it against real retention labels.
LOW_MOTION: Final = 0.006
OCR_MIN_CONFIDENCE: Final = 0.6


def _dead(motion: float, signals: tuple[bool | None, ...]) -> bool | None:
    """Dead means still, silent, textless and faceless. Unknown signals make the answer unknown."""
    if motion >= LOW_MOTION or True in signals:
        return False
    if None in signals:
        return None
    return True


def build_timeline(
    *,
    video: VideoInfo,
    visual: VisualResult,
    keyframes: KeyframeResult,
    audio: AudioResult,
    transcript: Transcript | None,
    stages: Sequence[StageRun] = (),
    warnings: Sequence[str] = (),
) -> Timeline:
    spans = window_grid(video.duration_s)
    if len(visual.windows) != len(spans):
        raise ValueError(
            f"visual stage has {len(visual.windows)} windows, the video needs {len(spans)}"
        )
    if audio.has_audio and len(audio.window_dbfs) != len(spans):
        raise ValueError(
            f"audio stage has {len(audio.window_dbfs)} windows, the video needs {len(spans)}"
        )
    texts = [line for line in keyframes.ocr if line.confidence >= OCR_MIN_CONFIDENCE]
    windows: list[Window] = []
    for span, vis in zip(spans, visual.windows, strict=True):
        has_speech = (
            None
            if transcript is None
            else any(w.start < span.end and w.end > span.start for w in transcript.words)
        )
        has_text = (
            None
            if not keyframes.ocr_available
            else any(span.start <= x.t < span.end for x in texts)
        )
        has_face = (
            None
            if not keyframes.faces_available
            else any(span.start <= f.t < span.end and f.count > 0 for f in keyframes.faces)
        )
        windows.append(
            Window(
                index=span.index,
                start=span.start,
                end=span.end,
                motion=vis.motion,
                brightness=vis.brightness,
                colorfulness=vis.colorfulness,
                loudness_dbfs=audio.window_dbfs[span.index] if audio.has_audio else None,
                has_speech=has_speech,
                has_text=has_text,
                has_face=has_face,
                cut_count=sum(span.start <= c < span.end for c in visual.cuts),
                dead=_dead(vis.motion, (has_speech, has_text, has_face)),
            )
        )
    return Timeline(
        video=video,
        hook_horizon_s=HOOK_HORIZON_S,
        window_s=WINDOW_S,
        windows=windows,
        cuts=list(visual.cuts),
        transcript=transcript,
        ocr=list(keyframes.ocr),
        faces=list(keyframes.faces),
        audio=audio,
        evidence=build_evidence(video, windows, visual, keyframes, audio, transcript),
        stages=list(stages),
        warnings=list(warnings),
    )


def _ev(
    kind: EvidenceKind,
    label: str,
    t: float | None,
    value: float | None,
    unit: str,
    detail: str,
    *,
    ev_id: str | None = None,
) -> Evidence:
    return Evidence(
        id=ev_id or f"ev.{kind}", kind=kind, label=label, t=t, value=value, unit=unit, detail=detail
    )


def build_evidence(
    video: VideoInfo,
    windows: Sequence[Window],
    visual: VisualResult,
    keyframes: KeyframeResult,
    audio: AudioResult,
    transcript: Transcript | None,
) -> list[Evidence]:
    """The evidence chips of the report, each with a stable id the explanation layer can cite."""
    horizon = min(video.duration_s, HOOK_HORIZON_S)
    out: list[Evidence] = []

    def first_time(
        kind: EvidenceKind, label: str, available: bool, times: list[float], what: str, stage: str
    ) -> None:
        if not available:
            out.append(_ev(kind, label, None, None, "s", f"{stage} was unavailable for this run."))
        elif not times:
            out.append(_ev(kind, label, None, None, "s", f"{stage} found no {what} in the video."))
        else:
            t = min(times)
            out.append(_ev(kind, label, t, t, "s", f"First {what} at {t:.2f} s."))

    faces = [f.t for f in keyframes.faces if f.count > 0]
    first_time(
        "first_face",
        "Time to first face",
        keyframes.faces_available,
        faces,
        "face",
        "Face detection",
    )
    words = transcript.words if transcript is not None else []
    first_time(
        "first_word",
        "Time to first word",
        transcript is not None,
        [w.start for w in words],
        "speech",
        "Speech recognition",
    )
    texts = [x for x in keyframes.ocr if x.confidence >= OCR_MIN_CONFIDENCE]
    first_time(
        "first_text",
        "Time to first on-screen text",
        keyframes.ocr_available,
        [x.t for x in texts],
        "on-screen text",
        "Text recognition",
    )

    sound_at = min(audio.leading_silence_s, video.duration_s)
    if not audio.has_audio:
        out.append(
            _ev(
                "leading_silence",
                "Leading silence",
                0.0,
                audio.leading_silence_s,
                "s",
                "The video has no audio track.",
            )
        )
    else:
        out.append(
            _ev(
                "leading_silence",
                "Leading silence",
                sound_at,
                audio.leading_silence_s,
                "s",
                f"Sound starts at {sound_at:.2f} s.",
            )
        )

    hook_cuts = [c for c in visual.cuts if c < horizon]
    cut_list = ", ".join(f"{c:.2f} s" for c in hook_cuts) or "none"
    out.append(
        _ev(
            "cuts_5s",
            "Cuts in the first 5 s",
            hook_cuts[0] if hook_cuts else None,
            float(len(hook_cuts)),
            "count",
            f"Cuts at: {cut_list}.",
        )
    )

    if audio.has_audio:
        out.append(
            _ev(
                "loudness_ramp",
                "Level ramp in the hook",
                None,
                audio.slope_db_per_s,
                "dB/s",
                f"Audio level changes by {audio.slope_db_per_s:+.1f} dB per second "
                f"over the first {horizon:g} s.",
            )
        )
    else:
        out.append(
            _ev(
                "loudness_ramp",
                "Level ramp in the hook",
                None,
                None,
                "dB/s",
                "The video has no audio track.",
            )
        )

    motion = sum(w.motion for w in windows) / len(windows)
    out.append(
        _ev(
            "motion_5s",
            "Motion in the hook",
            None,
            motion,
            "0-1",
            f"Mean frame to frame change of {motion:.3f} over the first {horizon:g} s.",
        )
    )

    hook_words = [w for w in words if w.start < horizon]
    if transcript is None:
        out.append(
            _ev(
                "speech_rate",
                "Speech rate in the hook",
                None,
                None,
                "words/s",
                "Speech recognition was unavailable for this run.",
            )
        )
    elif (
        len(hook_words) >= 2
        and (span := min(hook_words[-1].end, horizon) - hook_words[0].start) > 0
    ):
        rate = len(hook_words) / span
        out.append(
            _ev(
                "speech_rate",
                "Speech rate in the hook",
                hook_words[0].start,
                rate,
                "words/s",
                f"{len(hook_words)} words in {span:.2f} s.",
            )
        )
    else:
        out.append(
            _ev(
                "speech_rate",
                "Speech rate in the hook",
                None,
                None,
                "words/s",
                f"Fewer than 2 words in the first {horizon:g} s.",
            )
        )

    hook_texts = [x for x in texts if x.t < horizon]
    _text_evidence(out, keyframes.ocr_available, hook_texts, video.orientation)

    for w in windows:
        if w.dead:
            out.append(
                _ev(
                    "dead_window",
                    "Dead moment",
                    w.start,
                    w.motion,
                    "0-1",
                    "No speech, no on-screen text, no face and almost no motion "
                    f"from {w.start:.2f} to {w.end:.2f} s.",
                    ev_id=f"ev.dead.w{w.index:02d}",
                )
            )
    return out


def _text_evidence(
    out: list[Evidence], available: bool, hook_texts: Sequence[Any], orientation: str
) -> None:
    if not available or not hook_texts:
        why = (
            "Text recognition was unavailable for this run."
            if not available
            else "No on-screen text in the hook."
        )
        out.append(
            _ev("text_size", "Smallest text in the hook", None, None, "% of frame height", why)
        )
        out.append(
            _ev("text_contrast", "Lowest text contrast in the hook", None, None, "WCAG ratio", why)
        )
        out.append(_ev("safe_zone", "Text under the platform UI", None, None, "lines", why))
        return
    smallest = min(hook_texts, key=lambda x: x.text_height_frac)
    out.append(
        _ev(
            "text_size",
            "Smallest text in the hook",
            smallest.t,
            smallest.text_height_frac * 100.0,
            "% of frame height",
            f"Smallest text line is {smallest.text_height_frac * 100:.1f}% of the frame height.",
        )
    )
    weakest = min(hook_texts, key=lambda x: x.contrast_ratio)
    out.append(
        _ev(
            "text_contrast",
            "Lowest text contrast in the hook",
            weakest.t,
            weakest.contrast_ratio,
            "WCAG ratio",
            f"Lowest text contrast is {weakest.contrast_ratio:.1f}:1 "
            "(WCAG AA asks for 4.5:1, 3:1 for large text).",
        )
    )
    judged = [x for x in hook_texts if x.in_safe_zone is not None]
    if not judged:
        out.append(
            _ev(
                "safe_zone",
                "Text under the platform UI",
                None,
                None,
                "lines",
                f"No platform safe zone applies to {orientation} video.",
            )
        )
        return
    # The same caption is seen on many sampled frames: count distinct lines, keyed by their text.
    lines: dict[str, list[Any]] = {}
    for x in sorted(judged, key=lambda x: x.t):
        lines.setdefault(_line_key(x.text), []).append(x)
    outside = [samples for samples in lines.values() if any(not s.in_safe_zone for s in samples)]
    first = min((s.t for samples in outside for s in samples if not s.in_safe_zone), default=None)
    out.append(
        _ev(
            "safe_zone",
            "Text under the platform UI",
            first,
            float(len(outside)),
            "lines",
            f"{len(outside)} of {len(lines)} text lines sit where the app's own buttons "
            "and captions cover them.",
        )
    )


def _line_key(text: str) -> str:
    return " ".join("".join(ch for ch in text.casefold() if ch.isalnum() or ch.isspace()).split())


def timeline_json_schema() -> dict[str, Any]:
    """JSON Schema (draft 2020-12) of ``timeline.json``."""
    schema = Timeline.model_json_schema(mode="serialization")
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["title"] = "Hook Lab timeline"
    return schema
