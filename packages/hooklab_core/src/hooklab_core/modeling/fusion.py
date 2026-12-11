"""The Tier 1 fusion model's forward pass in NumPy (spec D4), so serving needs no PyTorch.

``ml/train/tier1.py`` trains the same network in PyTorch, checks that this function reproduces
its predictions, and saves the weights under the names in ``PARAM_SHAPES``.

Network, per clip:

* visual: 8 L2-normalised SigLIP 2 frame embeddings, attention pooled (a small tanh scorer and a
  softmax over frames), then a projection;
* audio: the standardised Whisper encoder mean, projected; text: the E5 embedding, projected;
* each projection goes through LayerNorm and GELU and is multiplied by its modality mask (1 if
  present, 0 if missing or dropped), so a masked modality contributes exactly nothing;
* head: the three projections plus the mask, a hidden layer, one logit; score = 100 x sigmoid.

Training drops whole modalities at random (modality dropout), so masking one at inference is a
valid ablation: that is how per-modality attribution is measured.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
from numpy.typing import NDArray

from hooklab_core.modeling.embeddings import AUDIO_DIM, N_FRAMES, TEXT_DIM, VISUAL_DIM

F32 = NDArray[np.float32]
MODALITIES: Final = ("visual", "audio", "text")
LN_EPS: Final = 1e-5

Shape = Callable[[int, int], tuple[int, ...]]
PARAM_SHAPES: Final[dict[str, Shape]] = {
    "att_w1": lambda h, a: (VISUAL_DIM, a),
    "att_b1": lambda h, a: (a,),
    "att_w2": lambda h, a: (a,),
    "vis_w": lambda h, a: (VISUAL_DIM, h),
    "vis_b": lambda h, a: (h,),
    "vis_g": lambda h, a: (h,),
    "vis_beta": lambda h, a: (h,),
    "aud_w": lambda h, a: (AUDIO_DIM, h),
    "aud_b": lambda h, a: (h,),
    "aud_g": lambda h, a: (h,),
    "aud_beta": lambda h, a: (h,),
    "txt_w": lambda h, a: (TEXT_DIM, h),
    "txt_b": lambda h, a: (h,),
    "txt_g": lambda h, a: (h,),
    "txt_beta": lambda h, a: (h,),
    "head_w1": lambda h, a: (3 * h + 3, h),
    "head_b1": lambda h, a: (h,),
    "head_w2": lambda h, a: (h,),
    "head_b2": lambda h, a: (1,),
}


@dataclass(frozen=True, slots=True)
class FusionInputs:
    visual: F32  # (B, N_FRAMES, VISUAL_DIM), frames L2-normalised
    audio: F32  # (B, AUDIO_DIM), standardised; zeros when missing
    text: F32  # (B, TEXT_DIM); zeros when missing
    mask: F32  # (B, 3): visual, audio, text present


def gelu(x: F32) -> F32:
    """GELU, tanh approximation (PyTorch ``approximate="tanh"``)."""
    c = np.float32(math.sqrt(2.0 / math.pi))
    return np.asarray(0.5 * x * (1.0 + np.tanh(c * (x + 0.044715 * x**3))), dtype=np.float32)


def layer_norm(x: F32, gain: F32, bias: F32) -> F32:
    mean = x.mean(axis=-1, keepdims=True)
    var = ((x - mean) ** 2).mean(axis=-1, keepdims=True)
    return np.asarray((x - mean) / np.sqrt(var + LN_EPS) * gain + bias, dtype=np.float32)


def _softmax(x: F32, axis: int) -> F32:
    z = np.exp(x - x.max(axis=axis, keepdims=True))
    return np.asarray(z / z.sum(axis=axis, keepdims=True), dtype=np.float32)


def fusion_logits(p: Mapping[str, F32], x: FusionInputs) -> F32:
    scores = np.tanh(x.visual @ p["att_w1"] + p["att_b1"]) @ p["att_w2"]  # (B, F)
    weights = _softmax(scores, axis=1)
    pooled = np.einsum("bf,bfd->bd", weights, x.visual)
    hv = gelu(layer_norm(pooled @ p["vis_w"] + p["vis_b"], p["vis_g"], p["vis_beta"]))
    ha = gelu(layer_norm(x.audio @ p["aud_w"] + p["aud_b"], p["aud_g"], p["aud_beta"]))
    ht = gelu(layer_norm(x.text @ p["txt_w"] + p["txt_b"], p["txt_g"], p["txt_beta"]))
    m = x.mask
    joined = np.concatenate([hv * m[:, :1], ha * m[:, 1:2], ht * m[:, 2:3], m], axis=1)
    hidden = gelu(joined @ p["head_w1"] + p["head_b1"])
    return np.asarray(hidden @ p["head_w2"] + p["head_b2"][0], dtype=np.float32)


def fusion_forward(p: Mapping[str, F32], x: FusionInputs) -> F32:
    """Scores on the 0 to 100 scale, one per clip."""
    logits = fusion_logits(p, x).astype(np.float64)
    return np.asarray(100.0 / (1.0 + np.exp(-logits)), dtype=np.float32)


def prepare_inputs(
    clips: Sequence[tuple[F32, F32 | None, F32 | None]],
    *,
    audio_mean: F32,
    audio_std: F32,
) -> FusionInputs:
    """Stack ``(visual, audio, text)`` per clip into model inputs, normalising as in training."""
    n = len(clips)
    visual = np.zeros((n, N_FRAMES, VISUAL_DIM), np.float32)
    audio = np.zeros((n, AUDIO_DIM), np.float32)
    text = np.zeros((n, TEXT_DIM), np.float32)
    mask = np.zeros((n, 3), np.float32)
    for i, (v, a, t) in enumerate(clips):
        if v.shape != (N_FRAMES, VISUAL_DIM):
            raise ValueError(f"visual embedding has shape {v.shape}")
        visual[i] = v / np.clip(np.linalg.norm(v, axis=1, keepdims=True), 1e-6, None)
        mask[i, 0] = 1.0
        if a is not None:
            audio[i] = (a - audio_mean) / audio_std
            mask[i, 1] = 1.0
        if t is not None:
            text[i] = t
            mask[i, 2] = 1.0
    return FusionInputs(visual=visual, audio=audio, text=text, mask=mask)


def ensemble_forward(members: Sequence[Mapping[str, F32]], x: FusionInputs) -> F32:
    """Mean score of the ensemble members."""
    return np.asarray(np.mean([fusion_forward(p, x) for p in members], axis=0), dtype=np.float32)
