"""Train and evaluate Tier 0 (spec D3, D7, D8): LightGBM on the hook features, split conformal.

Data: SnapUGC clips with timelines (scripts/snapugc_perceive.py), frozen splits in
ml/splits/snapugc_v1 minus excluded.txt (cross-split near-duplicates).

* train: 85% fit, 15% early stopping (a fixed hash of the id, so it never moves)
* val: conformal calibration of the 90% interval, nothing else
* test: every reported number, once

Baselines on the same test rows: the training median, and metadata only (title and description
statistics, no video).

The label is SnapUGC's ECR, rank-normalised to 0..1 by the dataset authors and shown here on a
0 to 100 scale: a prediction is a rank among Spotlight videos, not a share of viewers (ADR 0010).

Run: uv run python ml/train/tier0.py
Writes: data/models/tier0/<version>/ (gitignored), evals/results/tier0.json and tier0.md
"""

from __future__ import annotations

import hashlib
import json
import math
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import lightgbm as lgb
import numpy as np
from numpy.typing import NDArray

from hooklab_core.dataset.snapugc import read_labels
from hooklab_core.modeling.conformal import conformal_halfwidth, coverage
from hooklab_core.modeling.features import FEATURE_NAMES, feature_vector
from hooklab_core.modeling.metrics import summarize
from hooklab_core.perception.schema import Timeline

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "snapugc"
SPLITS = ROOT / "ml" / "splits" / "snapugc_v1"
RESULTS = ROOT / "evals" / "results"
MODELS = ROOT / "data" / "models" / "tier0"
SEED = 20261210
RESAMPLES = 1000
PARAMS: dict[str, Any] = {
    "objective": "regression",
    "learning_rate": 0.03,
    "num_leaves": 15,
    "min_data_in_leaf": 20,
    "feature_fraction": 0.8,
    "bagging_fraction": 0.8,
    "bagging_freq": 1,
    "lambda_l2": 1.0,
    "seed": SEED,
    "deterministic": True,
    "num_threads": 0,
    "verbose": -1,
}
META_NAMES = ("title_chars", "desc_chars", "hashtags", "has_title", "has_desc", "digits")


def _early_stop_member(video_id: str) -> bool:
    return int(hashlib.sha256(f"es:{video_id}".encode()).hexdigest()[:8], 16) % 100 < 15


def _meta(title: str, description: str) -> list[float]:
    text = f"{title} {description}"
    return [
        float(len(title)),
        float(len(description)),
        float(text.count("#")),
        1.0 if title else 0.0,
        1.0 if description else 0.0,
        float(sum(c.isdigit() for c in text)),
    ]


def _fit(
    x: NDArray[np.float64], y: NDArray[np.float64], es: NDArray[np.bool_], names: list[str]
) -> lgb.Booster:
    train = lgb.Dataset(x[~es], y[~es], feature_name=names, free_raw_data=False)
    valid = lgb.Dataset(x[es], y[es], reference=train)
    return lgb.train(
        PARAMS,
        train,
        num_boost_round=2000,
        valid_sets=[valid],
        callbacks=[lgb.early_stopping(100, verbose=False)],
    )


def main() -> int:
    labels = {r.id: r for r in read_labels(DATA / "raw" / "train_data.csv")}
    excluded = (
        set((SPLITS / "excluded.txt").read_text(encoding="utf-8").split())
        if (SPLITS / "excluded.txt").exists()
        else set()
    )
    rows: dict[str, list[tuple[str, list[float], list[float], float, Timeline]]] = {
        "train": [],
        "val": [],
        "test": [],
    }
    missing = 0
    for split in rows:
        for vid in (SPLITS / f"{split}.txt").read_text(encoding="utf-8").split():
            path = DATA / "timelines" / f"{vid}.json"
            if vid in excluded:
                continue
            if not path.exists():
                missing += 1
                continue
            timeline = Timeline.model_validate_json(path.read_text(encoding="utf-8"))
            row = labels[vid]
            if row.ecr is None:
                raise ValueError(f"{vid} has no ECR label")
            rows[split].append(
                (
                    vid,
                    feature_vector(timeline),
                    _meta(row.title, row.description),
                    row.ecr * 100,
                    timeline,
                )
            )
    counts = {k: len(v) for k, v in rows.items()}
    print(f"rows {counts}, excluded {len(excluded)}, missing timelines {missing}", flush=True)

    def arrays(split: str) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
        r = rows[split]
        return (
            np.array([x[1] for x in r], dtype=np.float64),
            np.array([x[2] for x in r], dtype=np.float64),
            np.array([x[3] for x in r], dtype=np.float64),
        )

    x_tr, m_tr, y_tr = arrays("train")
    x_va, _m_va, y_va = arrays("val")
    x_te, m_te, y_te = arrays("test")
    es = np.array([_early_stop_member(x[0]) for x in rows["train"]])

    model = _fit(x_tr, y_tr, es, list(FEATURE_NAMES))
    meta_model = _fit(m_tr, y_tr, es, list(META_NAMES))
    median = float(np.median(y_tr))

    half = conformal_halfwidth(y_va - model.predict(x_va), alpha=0.1)
    p_te = model.predict(x_te)

    # latency of the model step alone (features plus predict, one video at a time)
    lat = []
    for _vid, _f, _m, _y, tl in rows["test"][:200]:
        start = time.perf_counter()
        model.predict(np.array([feature_vector(tl)], dtype=np.float64))
        lat.append((time.perf_counter() - start) * 1000)
    lat.sort()

    contrib = model.predict(x_te, pred_contrib=True)[:, :-1]
    importance = sorted(
        zip(FEATURE_NAMES, np.abs(contrib).mean(axis=0), strict=True), key=lambda t: -t[1]
    )

    def slice_of(mask: NDArray[np.bool_]) -> dict[str, Any]:
        return (
            summarize(y_te[mask], p_te[mask], resamples=RESAMPLES, seed=SEED)
            if mask.sum() >= 30
            else {"n": int(mask.sum())}
        )

    words = np.array([f[FEATURE_NAMES.index("words_5s")] for f in x_te])
    dur = np.array([f[FEATURE_NAMES.index("duration_s")] for f in x_te])
    digest = hashlib.sha256(model.model_to_string().encode()).hexdigest()[:8]
    version = f"tier0-{datetime.now(UTC):%Y%m%d}-{digest}"
    result: dict[str, Any] = {
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "model_version": version,
        "label": "SnapUGC ECR, rank-normalised by the authors, x100: a rank among Spotlight videos",
        "split": "snapugc_v1 test (hash split of the id, near-duplicates excluded)",
        "rows": counts,
        "excluded_duplicates": len(excluded),
        "missing_timelines": missing,
        "best_iteration": model.best_iteration,
        "tiers": {
            "tier0_lightgbm": summarize(y_te, p_te, resamples=RESAMPLES, seed=SEED),
            "baseline_metadata_only": summarize(
                y_te, meta_model.predict(m_te), resamples=RESAMPLES, seed=SEED
            ),
            "baseline_train_median": {
                "n": len(y_te),
                "rmse": float(math.sqrt(float(np.mean((y_te - median) ** 2)))),
                "note": "a constant has no rank correlation",
            },
        },
        "slices": {
            "has_speech": slice_of(words > 0),
            "no_speech": slice_of(~(words > 0)),
            "clip_full_10s": slice_of(dur >= 9.9),
            "clip_shorter_than_10s": slice_of(dur < 9.9),
        },
        "conformal": {
            "target": 0.9,
            "halfwidth": half,
            "calibrated_on": "val",
            "test_coverage": coverage(y_te, p_te, half),
        },
        "latency_ms_model_step": {
            "p50": statistics.median(lat),
            "p95": lat[int(0.95 * (len(lat) - 1))],
        },
        "cost_inr_per_video": 0.0,
        "cost_note": "CPU only, no API calls; perception time is not included here",
        "shap_mean_abs_top10": [[n, float(v)] for n, v in importance[:10]],
    }
    out_dir = MODELS / version
    out_dir.mkdir(parents=True, exist_ok=True)
    model.save_model(str(out_dir / "model.txt"))
    (out_dir / "meta.json").write_text(
        json.dumps(
            {
                "model_version": version,
                "feature_names": list(FEATURE_NAMES),
                "conformal_halfwidth": half,
                "train_label_quantiles": np.percentile(y_tr, [0, 25, 50, 75, 100]).tolist(),
                "train_feature_p01_p99": np.nanpercentile(x_tr, [1, 99], axis=0).tolist(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (MODELS / "LATEST").write_text(version, encoding="utf-8")
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "tier0.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["tiers"]["tier0_lightgbm"], indent=1))
    print("coverage", result["conformal"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
