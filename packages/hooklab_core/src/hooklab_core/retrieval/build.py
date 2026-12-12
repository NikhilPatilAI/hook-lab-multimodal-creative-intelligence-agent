"""Library rows from perceived dataset videos: the text a video says and shows in its first
seconds, its measured hook features and its outcome label, exactly as the dataset gives it."""

from __future__ import annotations

from hooklab_core.perception.schema import Timeline
from hooklab_core.retrieval.examples import hook_features, query_text
from hooklab_core.retrieval.search import LibraryItemIn, Split

SOURCE = "snapugc"
# On-screen text read with less confidence is mostly noise (half-read stylised fonts): in the
# perceived SnapUGC videos real lines read at a median 0.99, noise around 0.5 to 0.6.
MIN_OCR_CONFIDENCE = 0.8


def library_item(
    source_id: str, split: Split, label: float, timeline: Timeline
) -> LibraryItemIn | None:
    """One library row, or ``None`` when the video says and shows no text in its first seconds
    (word and meaning search could never find it). Test videos never enter the library: they are
    kept for measuring the models, and a report must not be shown its own test answer."""
    if split == "test":
        raise ValueError("test-split videos never enter the library")
    readable = [line for line in timeline.ocr if line.confidence >= MIN_OCR_CONFIDENCE]
    hook = query_text(timeline.model_copy(update={"ocr": readable}))
    if hook is None:
        return None
    language = timeline.transcript.language if timeline.transcript is not None else "und"
    return LibraryItemIn(
        source=SOURCE,
        source_id=source_id,
        split=split,
        label=label,
        hook_text=hook,
        language=language[:16],
        features=hook_features(timeline),
    )
