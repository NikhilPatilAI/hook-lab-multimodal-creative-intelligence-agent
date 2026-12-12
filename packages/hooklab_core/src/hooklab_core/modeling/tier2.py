"""Tier 2 inputs (spec D5): what the fine-tuned vision language model sees, decided once here so the
pack script, the trainer and serving agree.

* Frames: 8 frames of the first 5 s at the Tier 1 times (``embeddings.frame_times``), resized so
  the long side is 448 px and both sides are whole 32 px tokens (Qwen3-VL and Qwen3.5 use 16 px
  patches merged 2 x 2). A 9:16 Short becomes 256 x 448.
* Text: the title and the hook's speech and on-screen text in labelled blocks. The text is
  untrusted: it is a feature for a regression head, never an instruction, and it cannot close its
  own block (angle brackets are replaced) or run long (each block is capped).
* The train split's early-stopping members use the same hash as Tier 1, so both tiers hold out the
  same videos.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from typing import Final

TIER2_FRAMES: Final = 8
MAX_SIDE: Final = 448
TOKEN_PX: Final = 32
MAX_BLOCK_CHARS: Final = 600
INSTRUCTION: Final = "Rate how well the first 5 seconds of this short video keep viewers watching."
SPLITS: Final = ("train", "val", "test")

_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def frame_size(width: int, height: int) -> tuple[int, int]:
    """Output ``(width, height)``: long side ``MAX_SIDE``, each side a multiple of ``TOKEN_PX``."""
    if width <= 0 or height <= 0:
        raise ValueError("frame sides must be positive")
    scale = MAX_SIDE / max(width, height)

    def snap(side: int) -> int:
        return max(TOKEN_PX, round(side * scale / TOKEN_PX) * TOKEN_PX)

    return min(snap(width), MAX_SIDE), min(snap(height), MAX_SIDE)


def _block(text: str | None) -> str:
    cleaned = _CONTROL.sub("", text or "").replace("<", "\u2039").replace(">", "\u203a").strip()
    return cleaned[:MAX_BLOCK_CHARS] or "none"


def model_input_text(title: str | None, hook: str | None) -> str:
    """The fixed text template that goes after the frames."""
    return (
        f"{INSTRUCTION}\n"
        f"<title>\n{_block(title)}\n</title>\n"
        f"<hook_text>\n{_block(hook)}\n</hook_text>"
    )


def early_stop_member(video_id: str) -> bool:
    """About 15% of train, by a hash of the id (the Tier 1 rule)."""
    return int(hashlib.sha256(f"es:{video_id}".encode()).hexdigest()[:8], 16) % 100 < 15


@dataclass(frozen=True)
class PackRow:
    """One video in the Tier 2 data pack (``rows.jsonl``). ``label`` is the SnapUGC rank, 0..100."""

    id: str
    split: str
    label: float
    early_stop: bool
    text: str
    frames: list[str]

    def __post_init__(self) -> None:
        if self.split not in SPLITS:
            raise ValueError(f"unknown split {self.split!r}")
        if not 0.0 <= self.label <= 100.0:
            raise ValueError(f"label {self.label} is outside 0..100")

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)

    @classmethod
    def from_json(cls, line: str) -> PackRow:
        data = json.loads(line)
        return cls(
            id=str(data["id"]),
            split=str(data["split"]),
            label=float(data["label"]),
            early_stop=bool(data["early_stop"]),
            text=str(data["text"]),
            frames=[str(f) for f in data["frames"]],
        )
