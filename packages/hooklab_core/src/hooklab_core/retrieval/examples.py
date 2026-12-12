"""Similar high-retention examples for a report: the query from the video's first seconds, the
library search, and "what it does in the first seconds" lines written by code from measured
features (shared features, not proven causes)."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, Final

from sqlalchemy import Engine

from hooklab_core.perception.schema import Timeline
from hooklab_core.retrieval.embed import TextEmbedder
from hooklab_core.retrieval.schema import ExampleItem, Examples, HookFeatures
from hooklab_core.retrieval.search import hybrid_search, library_size

if TYPE_CHECKING:
    from hooklab_core.config import Settings

log = logging.getLogger(__name__)

MAX_QUERY_CHARS: Final = 500
FAST_SPEECH_S: Final = 1.0
FAST_CUT_S: Final = 1.5
FAST_TEXT_S: Final = 1.0
FACE_WINDOW_S: Final = 1.0
EXAMPLES_K: Final = 3


def query_text(timeline: Timeline) -> str | None:
    """What the video says and shows in its first seconds, or ``None`` if it says and shows no
    text there (then only visual similarity could match it, which needs Tier 1)."""
    horizon = timeline.hook_horizon_s
    parts: list[str] = []
    if timeline.transcript is not None:
        words = [w.text.strip() for w in timeline.transcript.words if w.start < horizon]
        if words:
            parts.append(" ".join(w for w in words if w))
    for line in timeline.ocr:
        if line.t < horizon and line.text.strip() and line.text.strip() not in parts:
            parts.append(line.text.strip())
    joined = " ".join(parts).strip()
    return joined[:MAX_QUERY_CHARS] or None


def hook_features(timeline: Timeline) -> HookFeatures:
    horizon = timeline.hook_horizon_s
    speech: float | None = None
    if timeline.transcript is not None and timeline.transcript.words:
        first = min(w.start for w in timeline.transcript.words)
        speech = first if first < horizon else None
    cuts = sorted(c for c in timeline.cuts if c < horizon)
    texts = [line.t for line in timeline.ocr if line.t < horizon and line.text.strip()]
    early = [w for w in timeline.windows if w.start < FACE_WINDOW_S]
    face: bool | None
    if not early or any(w.has_face is None for w in early):
        face = None
    else:
        face = any(w.has_face for w in early)
    return HookFeatures(
        speech_onset_s=speech,
        first_cut_s=cuts[0] if cuts else None,
        cuts_in_hook=len(cuts),
        text_on_screen_s=min(texts) if texts else None,
        face_in_first_s=face,
        leading_silence_s=timeline.audio.leading_silence_s,
    )


def _yours(value: float | None, missing: str) -> str:
    return missing if value is None else f"{value:.1f} s"


def why_it_worked(item: HookFeatures, mine: HookFeatures) -> list[str]:
    """Up to three things the example does early, each set against the creator's own video."""
    lines: list[str] = []
    if item.speech_onset_s is not None and item.speech_onset_s <= FAST_SPEECH_S:
        yours = _yours(mine.speech_onset_s, "no speech in the first 5 s")
        lines.append(f"Speech starts at {item.speech_onset_s:.1f} s (yours: {yours}).")
    if item.first_cut_s is not None and item.first_cut_s <= FAST_CUT_S:
        yours = _yours(mine.first_cut_s, "no cut in the first 5 s")
        lines.append(f"First cut at {item.first_cut_s:.1f} s (yours: {yours}).")
    if item.text_on_screen_s is not None and item.text_on_screen_s <= FAST_TEXT_S:
        yours = _yours(mine.text_on_screen_s, "none in the first 5 s")
        lines.append(f"Text on screen from {item.text_on_screen_s:.1f} s (yours: {yours}).")
    if item.face_in_first_s:
        yours = {True: "a face too", False: "no face", None: "not measured"}[mine.face_in_first_s]
        lines.append(f"A face in the first second (yours: {yours}).")
    return lines[:3]


# A loaded model, a function that loads one (``None`` when unavailable), or no model at all.
EmbedderSource = TextEmbedder | Callable[[], TextEmbedder | None] | None


def _resolve(source: EmbedderSource) -> TextEmbedder | None:
    if source is None or isinstance(source, TextEmbedder):
        return source
    return source()


def find_examples(
    engine: Engine,
    timeline: Timeline,
    embedder: EmbedderSource,
    *,
    min_percentile: float,
    k: int = EXAMPLES_K,
) -> Examples:
    """Up to three train-split library videos that held viewers and resemble this one. Never
    raises: a lookup that fails becomes an ``unavailable`` block with the reason.

    Pass a loader rather than a loaded model where you can: the text model costs about 850 MB of
    memory and is loaded only once there is a library to search."""
    query = query_text(timeline)
    try:
        with engine.begin() as conn:
            if library_size(conn) == 0:
                return Examples(
                    status="unavailable",
                    reason="The reference library is empty: it is built from the labelled "
                    "training data, which is not loaded yet.",
                )
            if query is None:
                return Examples(
                    status="unavailable",
                    reason="This video has no speech or on-screen text in its first 5 seconds, "
                    "and the library is searched by words and meaning only (matching by look is "
                    "not built yet).",
                )
            result = hybrid_search(
                conn,
                query,
                _resolve(embedder),
                k=min(k, EXAMPLES_K),
                min_percentile=min_percentile,
            )
    except Exception:  # a broken lookup must not fail the analysis
        log.exception("hook library lookup failed")
        return Examples(status="unavailable", reason="The example lookup failed for this report.")
    if not result.hits:
        return Examples(
            status="unavailable",
            reason="No library video that held viewers matched this one's words or meaning.",
            mode=result.mode,
        )
    mine = hook_features(timeline)
    items = [
        ExampleItem(
            id=hit.id,
            source=hit.source,
            hook_text=hit.hook_text,
            label_percentile=hit.label_percentile,
            match=hit.match,
            why=why_it_worked(hit.features, mine),
        )
        for hit in result.hits
    ]
    return Examples(status="ok", mode=result.mode, items=items)


def library_lookup(
    settings: Settings, engine: Engine, embedder: TextEmbedder | None = None
) -> Callable[[Timeline, int], Examples]:
    """The agent's and the MCP server's ``search_hook_library`` backend. The embedder loads on
    first use; without it the lookup matches by words only."""
    from hooklab_core.retrieval.embed import LazyEmbedder

    lazy = LazyEmbedder(settings)

    def lookup(timeline: Timeline, k: int) -> Examples:
        source: EmbedderSource = embedder if embedder is not None else lazy.get
        return find_examples(
            engine, timeline, source, min_percentile=settings.library_min_percentile, k=k
        )

    return lookup
