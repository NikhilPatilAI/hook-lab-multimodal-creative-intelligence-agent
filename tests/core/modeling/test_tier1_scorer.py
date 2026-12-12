"""The Tier 1 scorer: fusion stacked with Tier 0, conformal interval, kNN OOD, fallbacks."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from tests.core.modeling.test_tier0_scorer import _train_tiny  # a real tiny Tier 0 on disk
from tests.core.server.timeline_factory import make_timeline

from hooklab_core.config import Settings
from hooklab_core.modeling.embeddings import (
    AUDIO_DIM,
    EMBED_VERSION,
    N_FRAMES,
    TEXT_DIM,
    VISUAL_DIM,
    ClipEmbedding,
)
from hooklab_core.modeling.fusion import PARAM_SHAPES
from hooklab_core.modeling.tier1 import Tier1Scorer, knn_distance, load_tier1, mean_visual
from hooklab_core.perception.schema import Timeline
from hooklab_core.scoring import load_scorer

HIDDEN, ATTN = 8, 4


def _write_tier1(root: Path, tier0_version: str, *, bank: np.ndarray) -> Path:
    rng = np.random.default_rng(3)
    version = "tier1-test-0001"
    out = root / version
    out.mkdir(parents=True)
    weights = {
        f"m{i}.{name}": rng.normal(scale=0.05, size=shape(HIDDEN, ATTN)).astype(np.float32)
        for i in range(2)
        for name, shape in PARAM_SHAPES.items()
    }
    np.savez(out / "weights.npz", **weights)
    np.savez(
        out / "norm.npz",
        audio_mean=np.zeros(AUDIO_DIM, np.float32),
        audio_std=np.ones(AUDIO_DIM, np.float32),
        ood_bank=bank.astype(np.float16),
    )
    (out / "meta.json").write_text(
        json.dumps(
            {
                "model_version": version,
                "embed_version": EMBED_VERSION,
                "tier0_version": tier0_version,
                "hidden": HIDDEN,
                "attn": ATTN,
                "members": 2,
                "blend_weight_tier1": 0.5,
                "conformal_halfwidth": 30.0,
                "ood_k": 2,
                "ood_threshold": 0.2,
            }
        ),
        encoding="utf-8",
    )
    (root / "LATEST").write_text(version, encoding="utf-8")
    return out


def _embedded(timeline: Timeline, visual: np.ndarray) -> Timeline:
    clip = ClipEmbedding(version=EMBED_VERSION, visual=visual, audio=None, text=None)
    return timeline.model_copy(update={"embeddings": clip.to_set()})


@pytest.fixture
def models(tmp_path: Path) -> tuple[Path, Path, np.ndarray]:
    tier0_root = _train_tiny(tmp_path / "tier0")
    tier0_version = "tier0-test-00000000"
    direction = np.zeros(VISUAL_DIM, np.float32)
    direction[0] = 1.0
    bank = np.tile(direction, (5, 1))
    tier1_root = tmp_path / "tier1"
    _write_tier1(tier1_root, tier0_version, bank=bank)
    return tier0_root, tier1_root, direction


def test_knn_distance_is_zero_for_a_training_clip_and_large_far_away() -> None:
    bank = np.array([[1, 0, 0], [0.6, 0.8, 0]], dtype=np.float32)
    d = knn_distance(bank, np.array([[1, 0, 0], [-1, 0, 0]], np.float32), k=1)
    assert d[0] == pytest.approx(0.0, abs=1e-6)
    assert d[1] == pytest.approx(1.6, abs=1e-6)


def test_mean_visual_is_unit_length() -> None:
    v = np.random.default_rng(0).normal(size=(4, N_FRAMES, VISUAL_DIM)).astype(np.float32)
    np.testing.assert_allclose(np.linalg.norm(mean_visual(v), axis=1), 1.0, rtol=1e-5)


def test_tier1_scores_a_timeline_with_embeddings(models: tuple[Path, Path, np.ndarray]) -> None:
    tier0_root, tier1_root, direction = models
    scorer = load_tier1(tier1_root, tier0_root)
    assert isinstance(scorer, Tier1Scorer)
    timeline = _embedded(make_timeline(), np.tile(direction, (N_FRAMES, 1)))
    result = scorer.score(timeline)
    assert result.status == "ok"
    assert result.tier == "tier1"
    assert result.percentile is not None
    assert result.interval_90 is not None
    assert result.interval_90[1] - result.interval_90[0] <= 60.0 + 0.2
    assert result.out_of_distribution is False
    assert "rank" in result.reason


def test_an_unlike_video_is_flagged_out_of_distribution(
    models: tuple[Path, Path, np.ndarray],
) -> None:
    tier0_root, tier1_root, _direction = models
    scorer = load_tier1(tier1_root, tier0_root)
    assert scorer is not None
    other = np.zeros(VISUAL_DIM, np.float32)
    other[1] = 1.0
    result = scorer.score(_embedded(make_timeline(), np.tile(other, (N_FRAMES, 1))))
    assert result.out_of_distribution is True


def test_without_embeddings_it_falls_back_to_tier0(models: tuple[Path, Path, np.ndarray]) -> None:
    tier0_root, tier1_root, _direction = models
    scorer = load_tier1(tier1_root, tier0_root)
    assert scorer is not None
    result = scorer.score(make_timeline())
    assert result.status == "ok"
    assert result.tier == "tier0"


def test_a_tier1_model_for_another_tier0_is_not_loaded(
    models: tuple[Path, Path, np.ndarray], tmp_path: Path
) -> None:
    tier0_root, tier1_root, _direction = models
    meta_path = tier1_root / "tier1-test-0001" / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["tier0_version"] = "tier0-other"
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(ValueError, match="Tier 0"):
        load_tier1(tier1_root, tier0_root)


def test_load_scorer_prefers_tier1_when_both_exist(
    models: tuple[Path, Path, np.ndarray],
) -> None:
    tier0_root, tier1_root, _direction = models
    settings = Settings(tier0_model_dir=tier0_root, tier1_model_dir=tier1_root)
    assert isinstance(load_scorer(settings), Tier1Scorer)


def test_load_scorer_keeps_tier0_when_tier1_is_broken(
    models: tuple[Path, Path, np.ndarray],
) -> None:
    tier0_root, tier1_root, _direction = models
    (tier1_root / "tier1-test-0001" / "weights.npz").write_bytes(b"not a zip")
    settings = Settings(tier0_model_dir=tier0_root, tier1_model_dir=tier1_root)
    assert load_scorer(settings).name == "tier0"


def test_member_scores_average_to_the_served_score(models: tuple[Path, Path, np.ndarray]) -> None:
    tier0_root, tier1_root, direction = models
    scorer = load_tier1(tier1_root, tier0_root)
    assert scorer is not None
    timeline = _embedded(make_timeline(), np.tile(direction, (N_FRAMES, 1)))
    members = scorer.member_scores(timeline)
    assert len(members) == len(scorer._members)
    served = scorer.score(timeline).percentile
    assert served is not None
    assert sum(members) / len(members) == pytest.approx(served, abs=0.06)
    assert len(scorer.member_scores(make_timeline())) == 1  # no embeddings: Tier 0 alone


def test_text_member_scores_use_the_text_branch_alone(
    models: tuple[Path, Path, np.ndarray],
) -> None:
    tier0_root, tier1_root, _direction = models
    scorer = load_tier1(tier1_root, tier0_root)
    assert scorer is not None
    rng = np.random.default_rng(0)
    text = rng.normal(size=(3, TEXT_DIM)).astype(np.float32)
    scores = scorer.text_member_scores(text)
    assert scores.shape == (len(scorer._members), 3)
    assert np.all((scores >= 0) & (scores <= 100))
    # Different texts, different scores; the same text twice, the same score.
    assert not np.allclose(scores[:, 0], scores[:, 1])
    again = scorer.text_member_scores(text[[0, 0]])
    assert np.allclose(again[:, 0], again[:, 1])
    assert np.allclose(again[:, 0], scores[:, 0], atol=1e-4)
    with pytest.raises(ValueError, match="text embeddings"):
        scorer.text_member_scores(text[:, :10])
