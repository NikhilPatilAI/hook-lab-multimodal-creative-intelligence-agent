"""Tier 0 scorer: a rank (percentile) with its conformal interval, never a hold rate."""

from __future__ import annotations

import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pytest
from pydantic import ValidationError
from tests.core.server.timeline_factory import make_timeline

from hooklab_core.config import Settings
from hooklab_core.modeling.features import FEATURE_NAMES
from hooklab_core.modeling.tier0 import Tier0Scorer, load_tier0
from hooklab_core.scoring import NoModelScorer, ScoreResult, load_scorer


def _train_tiny(root: Path, halfwidth: float = 20.0) -> Path:
    rng = np.random.default_rng(0)
    x = rng.random((200, len(FEATURE_NAMES)))
    y = 100 * x[:, 0]
    booster = lgb.train(
        {"objective": "regression", "verbose": -1, "num_leaves": 4, "seed": 0},
        lgb.Dataset(x, y, feature_name=list(FEATURE_NAMES)),
        num_boost_round=20,
    )
    version = "tier0-test-00000000"
    out = root / version
    out.mkdir(parents=True)
    booster.save_model(str(out / "model.txt"))
    meta = {
        "model_version": version,
        "feature_names": list(FEATURE_NAMES),
        "conformal_halfwidth": halfwidth,
        "train_feature_p01_p99": [[0.0] * len(FEATURE_NAMES), [1.0] * len(FEATURE_NAMES)],
    }
    (out / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    (root / "LATEST").write_text(version, encoding="utf-8")
    return root


def test_no_model_on_disk_means_no_tier0(tmp_path: Path) -> None:
    assert load_tier0(tmp_path / "missing") is None


def test_score_is_a_percentile_with_an_interval_not_a_hold_rate(tmp_path: Path) -> None:
    scorer = load_tier0(_train_tiny(tmp_path))
    assert isinstance(scorer, Tier0Scorer)
    result = scorer.score(make_timeline())
    assert result.status == "ok"
    assert result.tier == "tier0"
    assert result.model_version == "tier0-test-00000000"
    assert result.hold_rate_5s is None
    assert result.percentile is not None
    assert result.interval_90 is not None
    low, high = result.interval_90
    assert 0.0 <= low <= result.percentile <= high <= 100.0
    assert "rank" in result.reason.lower()


def test_the_interval_is_clipped_to_the_scale(tmp_path: Path) -> None:
    scorer = load_tier0(_train_tiny(tmp_path, halfwidth=500.0))
    assert scorer is not None
    assert scorer.score(make_timeline()).interval_90 == (0.0, 100.0)


def test_a_model_trained_on_other_features_is_refused(tmp_path: Path) -> None:
    root = _train_tiny(tmp_path)
    meta_path = root / "tier0-test-00000000" / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["feature_names"] = ["something_else"]
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(ValueError, match="features"):
        load_tier0(root)


def test_load_scorer_uses_tier0_when_a_model_exists(tmp_path: Path) -> None:
    settings = Settings(tier0_model_dir=_train_tiny(tmp_path))
    assert load_scorer(settings).name == "tier0"


def test_load_scorer_degrades_to_no_model(tmp_path: Path) -> None:
    assert isinstance(load_scorer(Settings(tier0_model_dir=tmp_path / "none")), NoModelScorer)


def test_a_broken_model_degrades_instead_of_crashing(tmp_path: Path) -> None:
    (tmp_path / "LATEST").write_text("tier0-gone", encoding="utf-8")
    assert isinstance(load_scorer(Settings(tier0_model_dir=tmp_path)), NoModelScorer)


def test_an_ok_score_needs_a_value() -> None:
    with pytest.raises(ValidationError):
        ScoreResult(status="ok", tier="t", model_version="v", interval_90=(1.0, 2.0), reason="r")


def test_an_ok_percentile_must_sit_inside_its_interval() -> None:
    with pytest.raises(ValidationError):
        ScoreResult(
            status="ok",
            tier="t",
            model_version="v",
            percentile=90.0,
            interval_90=(10.0, 20.0),
            reason="r",
        )
