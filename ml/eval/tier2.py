"""Evaluate Tier 2 and stack it on the served Tier 0 + Tier 1 model (spec D5, D7, M6).

Inputs: a Tier 2 run pulled from Kaggle (predictions.jsonl with val and test rows, result.json),
the data pack's labels, and the served Tier 1 model with the embedding cache, from which the served
stack's per-video predictions are rebuilt. The rebuild is checked against the committed Tier 1 test
Spearman before anything else is trusted.

* val: the blend weight of Tier 2 on the served stack, and the 90% split conformal half width
* test: every reported number, once, with 1,000-resample bootstrap intervals, plus a paired
  bootstrap of the Spearman gain from adding Tier 2 (same videos, same resamples)

    uv run python ml/eval/tier2.py data/models/tier2_runs/<run>
Writes evals/results/tier2.json and tier2.md.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from hooklab_core.modeling.conformal import conformal_halfwidth, coverage
from hooklab_core.modeling.embeddings import EMBED_VERSION
from hooklab_core.modeling.fusion import ensemble_forward, prepare_inputs
from hooklab_core.modeling.metrics import srocc, summarize
from hooklab_core.modeling.tier1 import load_tier1
from hooklab_core.perception.schema import Timeline

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "snapugc"
PACK = ROOT / "data" / "tier2_pack"
MODELS = ROOT / "data" / "models"
RESULTS = ROOT / "evals" / "results"
RESAMPLES = 1000
SEED = 20261212
PARITY_TOLERANCE = 0.002  # the rebuilt stack must give the committed Tier 1 test Spearman

F64 = NDArray[np.float64]


def served_stack(ids: list[str]) -> F64:
    """The served Tier 0 + Tier 1 score of each video, rebuilt from the embedding cache."""
    scorer = load_tier1(MODELS / "tier1", MODELS / "tier0")
    if scorer is None:
        raise SystemExit("install the served weights first (make weights)")
    out = []
    for vid in ids:
        timeline = Timeline.model_validate_json(
            (DATA / "timelines" / f"{vid}.json").read_text(encoding="utf-8")
        )
        p0 = float(scorer.tier0.predict([timeline])[0])
        with np.load(DATA / "embeddings" / f"{vid}.npz") as d:
            if str(d["version"]) != EMBED_VERSION:
                raise SystemExit(f"{vid}: embedding cache is not {EMBED_VERSION}")
            audio, text = d["audio"].astype(np.float32), d["text"].astype(np.float32)
            clip = (
                d["visual"].astype(np.float32),
                audio if audio.size else None,
                text if text.size else None,
            )
        x = prepare_inputs(
            [clip],
            audio_mean=scorer._audio_mean,
            audio_std=scorer._audio_std,
        )
        p1 = float(ensemble_forward(scorer._members, x)[0])
        out.append(float(np.clip(scorer.blend * p1 + (1 - scorer.blend) * p0, 0.0, 100.0)))
    return np.array(out)


def paired_gain(y: F64, base: F64, new: F64) -> dict[str, float]:
    """Spearman(new) minus Spearman(base) on the same resampled videos."""
    rng = np.random.default_rng(SEED)
    diffs = []
    for _ in range(RESAMPLES):
        idx = rng.integers(0, len(y), len(y))
        diffs.append(srocc(y[idx], new[idx]) - srocc(y[idx], base[idx]))
    low, high = np.percentile(diffs, [2.5, 97.5])
    return {"value": srocc(y, new) - srocc(y, base), "ci_low": float(low), "ci_high": float(high)}


def _fmt(m: dict[str, Any]) -> str:
    s = m["srocc"]
    return f"{s['value']:.3f} [{s['ci_low']:.3f}, {s['ci_high']:.3f}]"


def pick_run(path: Path) -> Path:
    """A run folder, or a sweep folder: then the run with the best train holdout Spearman.
    Val and test play no part in the choice."""
    if (path / "result.json").exists():
        return path
    best: tuple[float, Path] | None = None
    for result in sorted(path.glob("run*/result.json")):
        holdout = json.loads(result.read_text(encoding="utf-8")).get("best_holdout_srocc")
        if isinstance(holdout, int | float) and (best is None or holdout > best[0]):
            best = (float(holdout), result.parent)
    if best is None:
        raise SystemExit(f"no finished run under {path}")
    return best[1]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    run = pick_run(Path(sys.argv[1]))
    print(f"run: {run}")
    run_result = json.loads((run / "result.json").read_text(encoding="utf-8"))
    preds: dict[str, dict[str, float]] = {"val": {}, "test": {}}
    for line in (run / "predictions.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        preds[row["split"]][row["id"]] = float(row["pred"])
    labels = {}
    for line in (PACK / "rows.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        labels[row["id"]] = float(row["label"])

    def arrays(split: str) -> tuple[list[str], F64, F64, F64]:
        ids = sorted(preds[split])
        y = np.array([labels[i] for i in ids])
        return ids, y, np.array([preds[split][i] for i in ids]), served_stack(ids)

    _ids_va, y_va, p2_va, ps_va = arrays("val")
    _ids_te, y_te, p2_te, ps_te = arrays("test")
    committed = json.loads((RESULTS / "tier1.json").read_text(encoding="utf-8"))
    committed_rho = committed["tiers"]["stacked_tier0_tier1"]["srocc"]["value"]
    rebuilt_rho = srocc(y_te, ps_te)
    if len(y_te) == committed["tiers"]["stacked_tier0_tier1"]["n"] and (
        abs(rebuilt_rho - committed_rho) > PARITY_TOLERANCE
    ):
        raise SystemExit(
            f"rebuilt stack Spearman {rebuilt_rho:.4f} != committed {committed_rho:.4f}"
        )

    grid = [round(w, 2) for w in np.linspace(0.0, 1.0, 21)]
    blend = max(grid, key=lambda w: srocc(y_va, w * p2_va + (1 - w) * ps_va))
    pf_va = blend * p2_va + (1 - blend) * ps_va
    pf_te = blend * p2_te + (1 - blend) * ps_te
    half = conformal_halfwidth(y_va - pf_va, alpha=0.1)
    half2 = conformal_halfwidth(y_va - p2_va, alpha=0.1)
    body: dict[str, Any] = {
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "run": run.name,
        "tier2_config": run_result["config"],
        "tier2_device": run_result.get("device"),
        "tier2_holdout_history": run_result.get("history"),
        "label": "SnapUGC ECR, rank-normalised by the authors, x100: a rank among Spotlight videos",
        "split": "snapugc_v1 test (hash split of the id, near-duplicates excluded)",
        "rows": {"val": len(y_va), "test": len(y_te)},
        "stack_rebuild_check": {"rebuilt": rebuilt_rho, "committed": committed_rho},
        "blend_weight_tier2": blend,
        "tiers": {
            "tier2_alone": summarize(y_te, p2_te, resamples=RESAMPLES, seed=SEED),
            "stacked_tier0_tier1_tier2": summarize(y_te, pf_te, resamples=RESAMPLES, seed=SEED),
            "stacked_tier0_tier1_same_rows": summarize(y_te, ps_te, resamples=RESAMPLES, seed=SEED),
        },
        "srocc_gain_from_tier2_paired": paired_gain(y_te, ps_te, pf_te),
        "conformal": {
            "target": 0.9,
            "calibrated_on": "val",
            "stacked_halfwidth": half,
            "stacked_test_coverage": coverage(y_te, pf_te, half),
            "tier2_halfwidth": half2,
            "tier2_test_coverage": coverage(y_te, p2_te, half2),
        },
        "gpu_seconds_per_video": run_result.get("test_seconds_per_video"),
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "tier2.json").write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    t = body["tiers"]
    gain = body["srocc_gain_from_tier2_paired"]
    md = "\n".join(
        [
            "# Tier 2: fine-tuned vision language model",
            "",
            f"Measured {body['measured_at']} by `ml/eval/tier2.py` on {len(y_te)} test videos"
            f" (run `{run.name}`, {run_result['config']['model']}, {body['tier2_device']}).",
            "The label is a rank among Spotlight videos, not a share of viewers (ADR 0010).",
            "",
            "| Model | Spearman [95% CI] |",
            "|---|---|",
            f"| Tier 2 alone | {_fmt(t['tier2_alone'])} |",
            "| Served stack, Tier 0 + Tier 1 (same rows) |"
            f" {_fmt(t['stacked_tier0_tier1_same_rows'])} |",
            f"| Tier 0 + Tier 1 + Tier 2 (weight {blend} on Tier 2, set on val) |"
            f" {_fmt(t['stacked_tier0_tier1_tier2'])} |",
            "",
            f"Paired gain from adding Tier 2: {gain['value']:+.3f}"
            f" [{gain['ci_low']:+.3f}, {gain['ci_high']:+.3f}]."
            " Tier 2 helps only if this interval is above zero.",
            f"90% interval with Tier 2: plus or minus {half:.1f} rank points,"
            f" {body['conformal']['stacked_test_coverage']:.1%} test coverage.",
            "",
        ]
    )
    (RESULTS / "tier2.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
