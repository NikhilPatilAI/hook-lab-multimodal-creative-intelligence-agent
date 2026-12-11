"""The ``timeline.json`` contract: every perception stage's output and the assembled timeline.

All times are seconds from the start of the video. All boxes are normalized (see ``geometry``).
Text fields that come from the video (``Transcript.text``, ``OcrLine.text``) are untrusted data:
downstream LLM nodes must wrap them in labeled data blocks and never treat them as instructions.
"""

from __future__ import annotations

from typing import Annotated, Final, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from hooklab_core.perception.geometry import BBox

SCHEMA_VERSION: Final = "1.0.0"

Seconds = Annotated[float, Field(ge=0.0)]
Fraction = Annotated[float, Field(ge=0.0, le=1.0)]


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class StageRun(_Model):
    """How one stage ran: engine and version (the cache key), status, wall time."""

    name: str
    engine: str
    version: str
    status: Literal["ok", "degraded", "skipped"]
    seconds: Seconds
    cached: bool = False
    detail: str = ""


class VideoInfo(_Model):
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    filename: str
    duration_s: float = Field(gt=0.0)
    width: int = Field(ge=1)
    height: int = Field(ge=1)
    fps: float = Field(gt=0.0)
    has_audio: bool
    orientation: Literal["portrait", "landscape", "square"]
    container: str
    video_codec: str | None
    audio_codec: str | None


class Word(_Model):
    text: str
    start: Seconds
    end: Seconds
    probability: Fraction | None = None

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.end < self.start:
            raise ValueError("word end must not precede its start")
        return self


class Transcript(_Model):
    engine: str
    model: str
    language: str
    language_probability: Fraction | None
    text: str
    romanized: str | None
    words: list[Word]


class OcrLine(_Model):
    t: Seconds
    text: str
    script: Literal["latin", "devanagari", "mixed", "other"]
    confidence: Fraction
    bbox: BBox
    text_height_frac: Fraction
    contrast_ratio: float = Field(ge=1.0, le=21.0)
    in_safe_zone: bool | None


class FaceSample(_Model):
    """Face presence on one sampled frame: no identity, no landmarks, no attributes."""

    t: Seconds
    count: int = Field(ge=0)
    largest_area_frac: Fraction
    boxes: list[BBox]


class VisualWindow(_Model):
    motion: Fraction
    brightness: Fraction
    colorfulness: float = Field(ge=0.0)


class VisualResult(_Model):
    analysed_fps: float = Field(gt=0.0)
    windows: list[VisualWindow]
    cuts: list[Seconds]
    mean_motion: Fraction


class KeyframeResult(_Model):
    sampled: int = Field(ge=0)
    ocr_frames: int = Field(ge=0)
    ocr_available: bool
    faces_available: bool
    faces: list[FaceSample]
    ocr: list[OcrLine]


class AudioResult(_Model):
    has_audio: bool
    leading_silence_s: Seconds
    window_dbfs: list[float]
    mean_dbfs: float
    peak_dbfs: float
    slope_db_per_s: float


class Window(_Model):
    """One 0.5 s window of the hook. ``None`` flags mean the signal was unavailable, not absent."""

    index: int = Field(ge=0)
    start: Seconds
    end: Seconds
    motion: Fraction
    brightness: Fraction
    colorfulness: float = Field(ge=0.0)
    loudness_dbfs: float | None
    has_speech: bool | None
    has_text: bool | None
    has_face: bool | None
    cut_count: int = Field(ge=0)
    dead: bool | None


EvidenceKind = Literal[
    "first_face",
    "first_word",
    "first_text",
    "leading_silence",
    "cuts_5s",
    "loudness_ramp",
    "motion_5s",
    "speech_rate",
    "text_size",
    "text_contrast",
    "safe_zone",
    "dead_window",
]


class Evidence(_Model):
    """A citable, timestamped fact. LLM explanations may only cite these ids."""

    id: str = Field(pattern=r"^ev\.[a-z0-9_.]+$")
    kind: EvidenceKind
    label: str
    t: Seconds | None
    value: float | None
    unit: str
    detail: str


class EmbeddingSet(_Model):
    """Tier 1 inputs for the first 5 s, stored compactly: base64 little-endian float16.

    Kept with the timeline so a report can be re-scored without decoding the video again.
    ``audio`` is ``None`` without an audio track, ``text`` without speech or on-screen text."""

    version: str
    frames: int = Field(ge=1)
    visual: str
    audio: str | None
    text: str | None


class Timeline(_Model):
    schema_version: str = SCHEMA_VERSION
    video: VideoInfo
    hook_horizon_s: float
    window_s: float
    windows: list[Window]
    cuts: list[Seconds]
    transcript: Transcript | None
    ocr: list[OcrLine]
    faces: list[FaceSample]
    audio: AudioResult
    evidence: list[Evidence]
    stages: list[StageRun]
    warnings: list[str]
    embeddings: EmbeddingSet | None = None
