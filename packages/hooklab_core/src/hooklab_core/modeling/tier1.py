"""The Tier 1 scorer (spec D4, D7): embedding fusion stacked with Tier 0.

Score = w x Tier 1 + (1 - w) x Tier 0, with w chosen on validation, and the split conformal 90%
interval of that stack. Like Tier 0 it is a **rank among the SnapUGC Spotlight training videos**
(``ScoreResult.percentile``), never a share of viewers (ADR 0010).

Out of distribution: the mean cosine distance from the clip's mean SigLIP 2 embedding to its
nearest training clips, above a threshold chosen on validation.

A timeline without embeddings (the stage was off or failed) is scored by Tier 0 alone, so a
report always gets the best score its inputs allow. Model files come from ``ml/train/tier1.py``:
``<root>/LATEST`` names a folder with ``weights.npz``, ``norm.npz`` and ``meta.json``.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Final

import numpy as np
from numpy.typing import NDArray

from hooklab_core.modeling.embeddings import (
    AUDIO_DIM,
    N_FRAMES,
    TEXT_DIM,
    VISUAL_DIM,
    ClipEmbedding,
)
from hooklab_core.modeling.fusion import (
    PARAM_SHAPES,
    FusionInputs,
    ensemble_forward,
    fusion_forward,
    prepare_inputs,
)
from hooklab_core.modeling.tier0 import Tier0Scorer, load_tier0
from hooklab_core.perception.schema import Timeline
from hooklab_core.scoring import ScoreResult

OOD_K: Final = 5
F32 = NDArray[np.float32]

REASON: Final = (
    "Predicted rank among the Snapchat Spotlight videos Hook Lab trained on (0 to 100), from "
    "what the first 5 seconds look, sound and read like plus the hook features, with a 90% "
    "interval. A rank, not a share of viewers; predicted, not guaranteed."
)


def mean_visual(visual: F32) -> F32:
    """Unit-length mean of the frame embeddings, ``(B, frames, D) -> (B, D)``."""
    frames = visual / np.clip(np.linalg.norm(visual, axis=-1, keepdims=True), 1e-6, None)
    mean = frames.mean(axis=1)
    return np.asarray(
        mean / np.clip(np.linalg.norm(mean, axis=1, keepdims=True), 1e-6, None), dtype=np.float32
    )


def knn_distance(bank: F32, queries: F32, *, k: int) -> F32:
    """Mean cosine distance from each unit-length query to its ``k`` nearest bank rows."""
    sims = queries.astype(np.float32) @ bank.astype(np.float32).T
    k = min(k, bank.shape[0])
    nearest = -np.sort(-sims, axis=1)[:, :k]
    return np.asarray(1.0 - nearest.mean(axis=1), dtype=np.float32)


class Tier1Scorer:
    name = "tier1"

    def __init__(self, version_dir: Path, tier0: Tier0Scorer) -> None:
        meta = json.loads((version_dir / "meta.json").read_text(encoding="utf-8"))
        if meta["tier0_version"] != tier0.version:
            raise ValueError(
                f"{version_dir.name} was stacked with Tier 0 {meta['tier0_version']}, "
                f"but {tier0.version} is installed"
            )
        self.version: str = meta["model_version"]
        self.embed_version: str = meta["embed_version"]
        self.blend = float(meta["blend_weight_tier1"])
        self.halfwidth = float(meta["conformal_halfwidth"])
        self.ood_k = int(meta["ood_k"])
        self.ood_threshold = float(meta["ood_threshold"])
        hidden, attn = int(meta["hidden"]), int(meta["attn"])
        with np.load(version_dir / "weights.npz") as weights:
            self._members = [
                {name: weights[f"m{i}.{name}"].astype(np.float32) for name in PARAM_SHAPES}
                for i in range(int(meta["members"]))
            ]
        for member in self._members:
            for name, shape in PARAM_SHAPES.items():
                if member[name].shape != shape(hidden, attn):
                    raise ValueError(f"{version_dir.name}: {name} has the wrong shape")
        with np.load(version_dir / "norm.npz") as norm:
            self._audio_mean = norm["audio_mean"].astype(np.float32)
            self._audio_std = norm["audio_std"].astype(np.float32)
            self._bank = norm["ood_bank"].astype(np.float32)
        self.tier0 = tier0

    def _clip(self, timeline: Timeline) -> ClipEmbedding | None:
        data = timeline.embeddings
        if data is None or data.version != self.embed_version:
            return None
        return ClipEmbedding.from_set(data)

    def member_scores(self, timeline: Timeline) -> list[float]:
        """The stacked score as each ensemble member gives it (Tier 0's alone without embeddings).
        Hook Surgeon proves a gain only when every member agrees."""
        clip = self._clip(timeline)
        p0 = float(self.tier0.predict([timeline])[0])
        if clip is None:
            return [p0]
        x = prepare_inputs(
            [(clip.visual, clip.audio, clip.text)],
            audio_mean=self._audio_mean,
            audio_std=self._audio_std,
        )
        return [
            float(
                np.clip(self.blend * float(fusion_forward(m, x)[0]) + (1 - self.blend) * p0, 0, 100)
            )
            for m in self._members
        ]

    def text_member_scores(self, text: F32) -> F32:
        """Each member's score from E5 text embeddings alone, shape ``(members, n)``: frames and
        audio are masked, as modality dropout trained the model to accept. Script Doctor scores
        a hook this way before anything is filmed; ``ml/eval/text_branch.py`` measures it. Not
        blended with Tier 0, which needs a video."""
        if text.ndim != 2 or text.shape[1] != TEXT_DIM:
            raise ValueError(f"text embeddings must have shape (n, {TEXT_DIM}), got {text.shape}")
        n = text.shape[0]
        mask = np.zeros((n, 3), np.float32)
        mask[:, 2] = 1.0
        x = FusionInputs(
            visual=np.zeros((n, N_FRAMES, VISUAL_DIM), np.float32),
            audio=np.zeros((n, AUDIO_DIM), np.float32),
            text=text.astype(np.float32),
            mask=mask,
        )
        return np.stack([fusion_forward(m, x) for m in self._members]).astype(np.float32)

    def score(self, timeline: Timeline) -> ScoreResult:
        clip = self._clip(timeline)
        if clip is None:
            return self.tier0.score(timeline)
        x = prepare_inputs(
            [(clip.visual, clip.audio, clip.text)],
            audio_mean=self._audio_mean,
            audio_std=self._audio_std,
        )
        p1 = float(ensemble_forward(self._members, x)[0])
        p0 = float(self.tier0.predict([timeline])[0])
        value = float(np.clip(self.blend * p1 + (1 - self.blend) * p0, 0.0, 100.0))
        half = self.halfwidth if math.isfinite(self.halfwidth) else 100.0
        distance = float(knn_distance(self._bank, mean_visual(x.visual), k=self.ood_k)[0])
        return ScoreResult(
            status="ok",
            tier=self.name,
            model_version=f"{self.version}+{self.tier0.version}",
            percentile=round(value, 1),
            interval_90=(round(max(0.0, value - half), 1), round(min(100.0, value + half), 1)),
            out_of_distribution=distance > self.ood_threshold,
            reason=REASON,
        )


def load_tier1(root: Path, tier0_root: Path) -> Tier1Scorer | None:
    """The latest Tier 1 model, stacked on the installed Tier 0; None if either is missing."""
    latest = root / "LATEST"
    if not latest.exists():
        return None
    tier0 = load_tier0(tier0_root)
    if tier0 is None:
        return None
    return Tier1Scorer(root / latest.read_text(encoding="utf-8").strip(), tier0)
