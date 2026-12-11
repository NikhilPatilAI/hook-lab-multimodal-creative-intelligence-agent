"""The Tier 1 fusion forward pass in NumPy (what serving runs; training mirrors it in PyTorch)."""

from __future__ import annotations

import numpy as np
import pytest

from hooklab_core.modeling.embeddings import AUDIO_DIM, N_FRAMES, TEXT_DIM, VISUAL_DIM
from hooklab_core.modeling.fusion import (
    PARAM_SHAPES,
    FusionInputs,
    fusion_forward,
    gelu,
    layer_norm,
    prepare_inputs,
)

HIDDEN, ATTN = 8, 4


def _params(seed: int = 0) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    return {
        name: rng.normal(scale=0.05, size=shape(HIDDEN, ATTN)).astype(np.float32)
        for name, shape in PARAM_SHAPES.items()
    }


def _inputs(batch: int = 3, seed: int = 1) -> FusionInputs:
    rng = np.random.default_rng(seed)
    return FusionInputs(
        visual=rng.normal(size=(batch, N_FRAMES, VISUAL_DIM)).astype(np.float32),
        audio=rng.normal(size=(batch, AUDIO_DIM)).astype(np.float32),
        text=rng.normal(size=(batch, TEXT_DIM)).astype(np.float32),
        mask=np.ones((batch, 3), dtype=np.float32),
    )


def test_gelu_matches_the_tanh_approximation_at_known_points() -> None:
    x = np.array([-3.0, 0.0, 1.0, 3.0], dtype=np.float32)
    np.testing.assert_allclose(gelu(x), [-0.00363752, 0.0, 0.8411920, 2.9963627], atol=1e-5)


def test_layer_norm_centres_and_scales() -> None:
    x = np.array([[1.0, 2.0, 3.0, 4.0]], dtype=np.float32)
    out = layer_norm(x, np.ones(4, np.float32), np.zeros(4, np.float32))
    assert abs(float(out.mean())) < 1e-6
    assert float(out.std()) == pytest.approx(1.0, abs=1e-3)


def test_the_forward_pass_gives_one_score_per_clip_within_0_and_100() -> None:
    out = fusion_forward(_params(), _inputs())
    assert out.shape == (3,)
    assert np.all((out >= 0.0) & (out <= 100.0))


def test_a_masked_modality_has_no_effect_whatever_its_values() -> None:
    params, x = _params(), _inputs()
    x.mask[:, 1] = 0.0
    changed = FusionInputs(x.visual, x.audio * 50.0, x.text, x.mask)
    np.testing.assert_allclose(fusion_forward(params, x), fusion_forward(params, changed))


def test_frame_order_does_not_matter_to_attention_pooling() -> None:
    params, x = _params(), _inputs()
    shuffled = FusionInputs(x.visual[:, ::-1].copy(), x.audio, x.text, x.mask)
    np.testing.assert_allclose(
        fusion_forward(params, x), fusion_forward(params, shuffled), rtol=1e-5, atol=1e-5
    )


def test_prepare_inputs_normalises_and_fills_missing_modalities_with_zeros() -> None:
    rng = np.random.default_rng(2)
    visual = rng.normal(size=(N_FRAMES, VISUAL_DIM)).astype(np.float32) * 7
    mean, std = np.ones(AUDIO_DIM, np.float32), np.full(AUDIO_DIM, 2.0, np.float32)
    x = prepare_inputs([(visual, None, None)], audio_mean=mean, audio_std=std)
    np.testing.assert_allclose(np.linalg.norm(x.visual[0], axis=1), 1.0, rtol=1e-5)
    assert x.mask.tolist() == [[1.0, 0.0, 0.0]]
    assert not x.audio.any()
    assert not x.text.any()
    audio = np.full(AUDIO_DIM, 3.0, np.float32)
    x = prepare_inputs([(visual, audio, None)], audio_mean=mean, audio_std=std)
    np.testing.assert_allclose(x.audio[0], 1.0)
    assert x.mask.tolist() == [[1.0, 1.0, 0.0]]
