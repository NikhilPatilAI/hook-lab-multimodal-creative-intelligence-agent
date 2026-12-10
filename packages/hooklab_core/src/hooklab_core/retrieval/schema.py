"""Shapes of the hook library: an item's measured hook features and the examples on a report."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Match = Literal["meaning", "words", "both"]


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class HookFeatures(_Model):
    """Measured by the perception pipeline from the first 5 seconds. ``None`` means the signal was
    not found in the first 5 s (or could not be measured), never a guess."""

    speech_onset_s: float | None = Field(ge=0.0)
    first_cut_s: float | None = Field(ge=0.0)
    cuts_in_hook: int = Field(ge=0)
    text_on_screen_s: float | None = Field(ge=0.0)
    face_in_first_s: bool | None
    leading_silence_s: float = Field(ge=0.0)


class ExampleItem(_Model):
    """One library video that held viewers, shown as text and measured features only."""

    id: uuid.UUID
    source: str
    hook_text: str
    label_percentile: float = Field(ge=0.0, le=100.0)
    match: Match
    why: list[str] = Field(max_length=3)


class Examples(_Model):
    status: Literal["ok", "unavailable"]
    reason: str = ""
    mode: Literal["hybrid", "words", "meaning", "none"] = "none"
    items: list[ExampleItem] = Field(default_factory=list, max_length=3)


UNAVAILABLE_NOT_RUN: Examples = Examples(
    status="unavailable",
    reason="Similar examples were not looked up for this report.",
)
