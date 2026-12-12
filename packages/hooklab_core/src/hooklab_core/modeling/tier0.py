"""The Tier 0 scorer: LightGBM on the hook features, with its split conformal 90% interval.

It reports a **rank among the SnapUGC Spotlight training videos** in ``ScoreResult.percentile``
and leaves ``hold_rate_5s`` empty, because the training label is rank-normalised (ADR 0010).

Model files come from ``ml/train/tier0.py``: ``<root>/LATEST`` names a version folder holding
``model.txt`` and ``meta.json``. They are never committed.
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from pathlib import Path
from typing import Final

import lightgbm as lgb
import numpy as np
from numpy.typing import NDArray

from hooklab_core.modeling.features import FEATURE_NAMES, feature_vector
from hooklab_core.perception.schema import Timeline
from hooklab_core.scoring import ScoreResult

# Crude out-of-distribution flag until Tier 1 embeddings give a real one (spec D7): the share of
# measured features outside the training 1st to 99th percentile range. Not tuned on val yet.
OOD_SHARE: Final = 0.25


class Tier0Scorer:
    name = "tier0"

    def __init__(self, version_dir: Path) -> None:
        meta = json.loads((version_dir / "meta.json").read_text(encoding="utf-8"))
        if list(meta["feature_names"]) != list(FEATURE_NAMES):
            raise ValueError(
                f"{version_dir.name} was trained on different features than this code computes"
            )
        self.version: str = meta["model_version"]
        self.halfwidth = float(meta["conformal_halfwidth"])
        low, high = meta["train_feature_p01_p99"]
        self._low = np.asarray(low, dtype=np.float64)
        self._high = np.asarray(high, dtype=np.float64)
        self._booster = lgb.Booster(model_file=str(version_dir / "model.txt"))

    def predict(self, timelines: Sequence[Timeline]) -> NDArray[np.float64]:
        """Raw predictions on the 0 to 100 scale, for stacking with Tier 1."""
        x = np.asarray([feature_vector(t) for t in timelines], dtype=np.float64)
        return np.clip(np.asarray(self._booster.predict(x), dtype=np.float64), 0.0, 100.0)

    def member_scores(self, timeline: Timeline) -> list[float]:
        """One model, one member: the raw prediction."""
        return [float(self.predict([timeline])[0])]

    def out_of_distribution(self, timeline: Timeline) -> bool:
        x = np.asarray(feature_vector(timeline), dtype=np.float64)
        measured = ~np.isnan(x)
        outside = measured & ((x < self._low) | (x > self._high))
        return bool(measured.any() and outside.sum() / measured.sum() > OOD_SHARE)

    def score(self, timeline: Timeline) -> ScoreResult:
        value = float(self.predict([timeline])[0])
        half = self.halfwidth if math.isfinite(self.halfwidth) else 100.0
        interval = (max(0.0, value - half), min(100.0, value + half))
        ood = self.out_of_distribution(timeline)
        return ScoreResult(
            status="ok",
            tier=self.name,
            model_version=self.version,
            percentile=round(value, 1),
            interval_90=(round(interval[0], 1), round(interval[1], 1)),
            out_of_distribution=ood,
            reason=(
                "Predicted rank among the Snapchat Spotlight videos Hook Lab trained on "
                "(0 to 100), "
                "with a 90% interval. A rank, not a share of viewers; predicted, not guaranteed."
            ),
        )


def load_tier0(root: Path) -> Tier0Scorer | None:
    """The latest trained Tier 0 model under ``root``, or None when none has been trained."""
    latest = root / "LATEST"
    if not latest.exists():
        return None
    return Tier0Scorer(root / latest.read_text(encoding="utf-8").strip())
