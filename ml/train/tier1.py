"""Train and evaluate Tier 1 (spec D4, D7, D8): embedding fusion, stacked with Tier 0.

Inputs: the embedding cache from ml/data/embed.py and the timelines, on the same frozen splits as
Tier 0 (ml/splits/snapugc_v1 minus excluded.txt).

* train: 85% fit, 15% early stopping and the small config search (the same id hash as Tier 0)
* val: the stacking weight with Tier 0, the 90% conformal interval, the OOD threshold
* test: every reported number, once

The network is in hooklab_core.modeling.fusion (NumPy, what serving runs); it is mirrored here in
PyTorch for training, and the script stops if the two disagree. Loss: MSE on the 0..1 scale plus
a pairwise logistic ranking loss (the headline metric is rank correlation). Whole modalities are
dropped at random in training (modality dropout), so masking one at test time is a valid
ablation; that gives the per-modality attribution. Five seeds are averaged.

The label is a rank among Spotlight videos, not a share of viewers (ADR 0010).

Run: uv run --group train python ml/train/tier1.py
Writes: data/models/tier1/<version>/ (gitignored), evals/results/tier1.json
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import torch
from numpy.typing import NDArray
from scipy.stats import spearmanr
from torch import nn

from hooklab_core.config import get_settings
from hooklab_core.dataset.snapugc import read_labels
from hooklab_core.modeling.conformal import conformal_halfwidth, coverage
from hooklab_core.modeling.embeddings import (
    EMBED_VERSION,
    ClipEmbedder,
    SiglipVision,
    WhisperEncoderAudio,
)
from hooklab_core.modeling.features import tier0_features
from hooklab_core.modeling.fusion import (
    PARAM_SHAPES,
    FusionInputs,
    ensemble_forward,
    prepare_inputs,
)
from hooklab_core.modeling.metrics import summarize
from hooklab_core.modeling.tier0 import load_tier0
from hooklab_core.modeling.tier1 import OOD_K, knn_distance, mean_visual
from hooklab_core.perception.asr import FasterWhisperEngine
from hooklab_core.perception.schema import Timeline
from hooklab_core.retrieval.embed import load_embedder

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "snapugc"
SPLITS = ROOT / "ml" / "splits" / "snapugc_v1"
RESULTS = ROOT / "evals" / "results"
MODELS = ROOT / "data" / "models" / "tier1"
TIER0 = ROOT / "data" / "models" / "tier0"
SEED = 20261211
RESAMPLES = 1000
MEMBERS = 5
ATTN = 32
DROPOUT = 0.3
MODALITY_DROP = 0.25
LR = 1e-3
WEIGHT_DECAY = 1e-2
BATCH = 64
MAX_EPOCHS = 300
PATIENCE = 30
MARGIN = 5.0  # rank points: pairs closer than this carry no ranking signal
GRID = [{"hidden": h, "rank_weight": w} for h in (32, 64) for w in (0.0, 0.05, 0.2)]
OOD_QUANTILE = 0.99
LATENCY_CLIPS = 20

Array = NDArray[np.float32]


def _early_stop_member(video_id: str) -> bool:
    return int(hashlib.sha256(f"es:{video_id}".encode()).hexdigest()[:8], 16) % 100 < 15


def _gelu(x: torch.Tensor) -> torch.Tensor:
    return nn.functional.gelu(x, approximate="tanh")


class Net(nn.Module):
    """The network of hooklab_core.modeling.fusion, parameter for parameter."""

    def __init__(self, hidden: int, attn: int) -> None:
        super().__init__()
        self.p = nn.ParameterDict(
            {
                name: nn.Parameter(torch.zeros(shape(hidden, attn)))
                for name, shape in PARAM_SHAPES.items()
            }
        )
        for name, param in self.p.items():
            if param.dim() == 2:
                nn.init.xavier_uniform_(param)
            elif name in ("att_w2", "head_w2"):
                nn.init.normal_(param, std=0.05)
            elif name.endswith("_g"):
                nn.init.ones_(param)
        self.drop = nn.Dropout(DROPOUT)

    def _ln(self, x: torch.Tensor, g: str, b: str) -> torch.Tensor:
        return nn.functional.layer_norm(x, (x.shape[-1],), self.p[g], self.p[b], eps=1e-5)

    def forward(
        self, v: torch.Tensor, a: torch.Tensor, t: torch.Tensor, m: torch.Tensor
    ) -> torch.Tensor:
        p = self.p
        scores = torch.tanh(v @ p["att_w1"] + p["att_b1"]) @ p["att_w2"]
        weights = torch.softmax(scores, dim=1)
        pooled = torch.einsum("bf,bfd->bd", weights, v)
        hv = self.drop(_gelu(self._ln(pooled @ p["vis_w"] + p["vis_b"], "vis_g", "vis_beta")))
        ha = self.drop(_gelu(self._ln(a @ p["aud_w"] + p["aud_b"], "aud_g", "aud_beta")))
        ht = self.drop(_gelu(self._ln(t @ p["txt_w"] + p["txt_b"], "txt_g", "txt_beta")))
        joined = torch.cat([hv * m[:, :1], ha * m[:, 1:2], ht * m[:, 2:3], m], dim=1)
        hidden = self.drop(_gelu(joined @ p["head_w1"] + p["head_b1"]))
        return hidden @ p["head_w2"] + p["head_b2"][0]

    def numpy_params(self) -> dict[str, Array]:
        return {k: v.detach().cpu().numpy().astype(np.float32) for k, v in self.p.items()}


def _tensors(x: FusionInputs, idx: NDArray[np.int64] | None = None) -> list[torch.Tensor]:
    arrays = [x.visual, x.audio, x.text, x.mask]
    if idx is not None:
        arrays = [a[idx] for a in arrays]
    return [torch.from_numpy(np.ascontiguousarray(a)) for a in arrays]


def _subset(x: FusionInputs, idx: NDArray[Any]) -> FusionInputs:
    return FusionInputs(x.visual[idx], x.audio[idx], x.text[idx], x.mask[idx])


def _predict(net: Net, x: FusionInputs) -> Array:
    net.eval()
    with torch.no_grad():
        z = net(*_tensors(x))
    return (100.0 * torch.sigmoid(z)).numpy().astype(np.float32)


def _srocc(y: NDArray[Any], p: NDArray[Any]) -> float:
    return float(spearmanr(y, p).statistic)


def train_member(
    x: FusionInputs,
    y: NDArray[np.float64],
    es: NDArray[np.bool_],
    *,
    seed: int,
    config: dict[str, Any],
) -> tuple[Net, float, int]:
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    net = Net(config["hidden"], ATTN)
    opt = torch.optim.AdamW(net.parameters(), lr=LR, weight_decay=WEIGHT_DECAY)
    fit = np.flatnonzero(~es)
    hold = _subset(x, np.flatnonzero(es))
    y_hold = y[es]
    best, best_state, best_epoch, waited = -math.inf, None, 0, 0
    for epoch in range(MAX_EPOCHS):
        net.train()
        order = rng.permutation(fit)
        for start in range(0, len(order), BATCH):
            idx = order[start : start + BATCH]
            v, a, t, m = _tensors(x, idx)
            keep = torch.from_numpy((rng.random(m.shape) > MODALITY_DROP).astype(np.float32))
            z = net(v, a, t, m * keep)
            target = torch.from_numpy((y[idx] / 100.0).astype(np.float32))
            loss = nn.functional.mse_loss(torch.sigmoid(z), target)
            if config["rank_weight"] > 0:
                diff_y = target[:, None] - target[None, :]
                pairs = diff_y > MARGIN / 100.0
                if pairs.any():
                    diff_z = z[:, None] - z[None, :]
                    loss = (
                        loss + config["rank_weight"] * nn.functional.softplus(-diff_z[pairs]).mean()
                    )
            opt.zero_grad()
            loss.backward()
            opt.step()
        score = _srocc(y_hold, _predict(net, hold))
        if score > best:
            best, best_epoch, waited = score, epoch, 0
            best_state = {k: v.detach().clone() for k, v in net.state_dict().items()}
        else:
            waited += 1
            if waited >= PATIENCE:
                break
    if best_state is not None:
        net.load_state_dict(best_state)
    net.eval()
    return net, best, best_epoch


def _load_clip(vid: str) -> tuple[Array, Array | None, Array | None] | None:
    path = DATA / "embeddings" / f"{vid}.npz"
    if not path.exists():
        return None
    with np.load(path) as d:
        if str(d["version"]) != EMBED_VERSION:
            return None
        audio = d["audio"].astype(np.float32)
        text = d["text"].astype(np.float32)
        return (
            d["visual"].astype(np.float32),
            audio if audio.size else None,
            text if text.size else None,
        )


def main() -> int:
    global MEMBERS, MAX_EPOCHS, GRID, LATENCY_CLIPS, MODELS, RESULTS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--smoke",
        type=Path,
        default=None,
        help="tiny run on whatever is embedded, writing only under this folder (a code check)",
    )
    args = parser.parse_args()
    if args.smoke is not None:
        MEMBERS, MAX_EPOCHS, GRID, LATENCY_CLIPS = 2, 3, GRID[:2], 2
        MODELS, RESULTS = args.smoke / "models", args.smoke / "results"
    labels = {r.id: r for r in read_labels(DATA / "raw" / "train_data.csv")}
    excluded = set((SPLITS / "excluded.txt").read_text(encoding="utf-8").split())
    tier0 = load_tier0(TIER0)
    if tier0 is None:
        raise SystemExit("train Tier 0 first (make eval): Tier 1 is stacked with it")
    rows: dict[str, list[tuple[str, tuple[Array, Array | None, Array | None], float, Timeline]]] = {
        "train": [],
        "val": [],
        "test": [],
    }
    missing = 0
    for split in rows:
        for vid in (SPLITS / f"{split}.txt").read_text(encoding="utf-8").split():
            tl_path = DATA / "timelines" / f"{vid}.json"
            if vid in excluded or not tl_path.exists():
                continue
            clip = _load_clip(vid)
            if clip is None:
                missing += 1
                continue
            ecr = labels[vid].ecr
            if ecr is None:
                raise ValueError(f"{vid} has no ECR label")
            timeline = Timeline.model_validate_json(tl_path.read_text(encoding="utf-8"))
            rows[split].append((vid, clip, ecr * 100, timeline))
    counts = {k: len(v) for k, v in rows.items()}
    print(f"rows {counts}, missing embeddings {missing}", flush=True)

    audio_train = np.stack([c[1] for _v, c, _y, _t in rows["train"] if c[1] is not None])
    audio_mean = audio_train.mean(axis=0).astype(np.float32)
    audio_std = (audio_train.std(axis=0) + 1e-6).astype(np.float32)

    def inputs(split: str) -> tuple[FusionInputs, NDArray[np.float64]]:
        r = rows[split]
        x = prepare_inputs([c for _v, c, _y, _t in r], audio_mean=audio_mean, audio_std=audio_std)
        return x, np.array([yv for _v, _c, yv, _t in r], dtype=np.float64)

    x_tr, y_tr = inputs("train")
    x_va, y_va = inputs("val")
    x_te, y_te = inputs("test")
    es = np.array([_early_stop_member(v) for v, _c, _y, _t in rows["train"]])

    # Small config search on the early-stopping rows of train only (val and test untouched).
    search = []
    for config in GRID:
        scores = [train_member(x_tr, y_tr, es, seed=SEED + s, config=config)[1] for s in range(2)]
        search.append({**config, "holdout_srocc": float(np.mean(scores))})
        print("search", search[-1], flush=True)
    best = max(search, key=lambda c: c["holdout_srocc"])
    config = {"hidden": best["hidden"], "rank_weight": best["rank_weight"]}

    nets, epochs = [], []
    for s in range(MEMBERS):
        net, _score, epoch = train_member(x_tr, y_tr, es, seed=SEED + 100 + s, config=config)
        nets.append(net)
        epochs.append(epoch)
    members = [n.numpy_params() for n in nets]

    # Serving runs NumPy: it must reproduce the PyTorch ensemble.
    torch_va = np.mean([_predict(n, x_va) for n in nets], axis=0)
    p1_va = ensemble_forward(members, x_va).astype(np.float64)
    parity = float(np.abs(torch_va - p1_va).max())
    if parity > 0.01:
        raise SystemExit(f"NumPy and PyTorch disagree by {parity:.4f} points")
    p1_te = ensemble_forward(members, x_te).astype(np.float64)

    p0_va = tier0.predict([t for *_r, t in rows["val"]])
    p0_te = tier0.predict([t for *_r, t in rows["test"]])

    # Stacking (spec D7): one blend weight, chosen on val.
    grid = [round(w, 2) for w in np.linspace(0.0, 1.0, 21)]
    blend = max(grid, key=lambda w: _srocc(y_va, w * p1_va + (1 - w) * p0_va))
    ps_va = blend * p1_va + (1 - blend) * p0_va
    ps_te = blend * p1_te + (1 - blend) * p0_te
    half_stacked = conformal_halfwidth(y_va - ps_va, alpha=0.1)
    half_tier1 = conformal_halfwidth(y_va - p1_va, alpha=0.1)

    # Modality ablation on test (valid because of modality dropout in training).
    ablation: dict[str, Any] = {}
    full = p1_te
    for k, name in enumerate(("visual", "audio", "text")):
        masked = FusionInputs(x_te.visual, x_te.audio, x_te.text, x_te.mask.copy())
        masked.mask[:, k] = 0.0
        p = ensemble_forward(members, masked).astype(np.float64)
        only = FusionInputs(x_te.visual, x_te.audio, x_te.text, x_te.mask.copy())
        only.mask[:, [j for j in range(3) if j != k]] = 0.0
        p_only = ensemble_forward(members, only).astype(np.float64)
        present = x_te.mask[:, k] > 0
        ablation[name] = {
            "present_in_test": int(present.sum()),
            "srocc_without": _srocc(y_te, p),
            "srocc_alone": _srocc(y_te, p_only) if name == "visual" else None,
            "mean_abs_change_when_removed": float(np.abs(full - p)[present].mean())
            if present.any()
            else None,
        }

    # OOD (spec D7): kNN cosine distance in SigLIP space to the training clips, cut on val.
    bank = mean_visual(x_tr.visual)
    d_va = knn_distance(bank, mean_visual(x_va.visual), k=OOD_K)
    d_te = knn_distance(bank, mean_visual(x_te.visual), k=OOD_K)
    ood_threshold = float(np.quantile(d_va, OOD_QUANTILE))

    # Latency: the fusion step alone, and the embeddings stage on real clips, one at a time.
    fusion_ms = []
    for i in range(min(200, len(y_te))):
        one = _subset(x_te, np.array([i]))
        start = time.perf_counter()
        ensemble_forward(members, one)
        fusion_ms.append((time.perf_counter() - start) * 1000)
    fusion_ms.sort()
    settings = get_settings()
    asr = FasterWhisperEngine("small", cache_dir=settings.cache_dir, compute_type="int8")
    embedder = ClipEmbedder(
        vision=SiglipVision(settings.cache_dir, allow_download=False),
        audio=WhisperEncoderAudio(asr._load),
        text=load_embedder(settings),
    )
    first_vid, *_rest = rows["test"][0]
    embedder.embed(DATA / "clips" / f"{first_vid}.mp4", None, rows["test"][0][3], timeout_s=120)
    embed_ms = []
    for vid, _c, _y, timeline in rows["test"][1 : LATENCY_CLIPS + 1]:
        start = time.perf_counter()
        embedder.embed(DATA / "clips" / f"{vid}.mp4", None, timeline, timeout_s=120)
        embed_ms.append((time.perf_counter() - start) * 1000)
    embed_ms.sort()

    def slice_of(mask: NDArray[np.bool_]) -> dict[str, Any]:
        return (
            summarize(y_te[mask], ps_te[mask], resamples=RESAMPLES, seed=SEED)
            if mask.sum() >= 30
            else {"n": int(mask.sum())}
        )

    timelines_te = [t for *_r, t in rows["test"]]
    # same definition as Tier 0's slices: at least one word starting in the first 5 s
    speech = np.array([tier0_features(t)["words_5s"] > 0 for t in timelines_te])
    full_clip = np.array([t.video.duration_s >= 9.9 for t in timelines_te])

    buffer = io.BytesIO()
    np.savez(buffer, **{f"m{i}.{k}": v for i, p in enumerate(members) for k, v in p.items()})
    digest = hashlib.sha256(buffer.getvalue()).hexdigest()[:8]
    version = f"tier1-{datetime.now(UTC):%Y%m%d}-{digest}"
    result: dict[str, Any] = {
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "model_version": version,
        "stacked_with": tier0.version,
        "embed_version": EMBED_VERSION,
        "label": "SnapUGC ECR, rank-normalised by the authors, x100: a rank among Spotlight videos",
        "split": "snapugc_v1 test (hash split of the id, near-duplicates excluded)",
        "rows": counts,
        "missing_embeddings": missing,
        "config_search": search,
        "config": config,
        "members": MEMBERS,
        "best_epochs": epochs,
        "numpy_parity_max_abs": parity,
        "blend_weight_tier1": blend,
        "tiers": {
            "tier1_fusion": summarize(y_te, p1_te, resamples=RESAMPLES, seed=SEED),
            "stacked_tier0_tier1": summarize(y_te, ps_te, resamples=RESAMPLES, seed=SEED),
            "tier0_same_rows": summarize(y_te, p0_te, resamples=RESAMPLES, seed=SEED),
        },
        "modality_ablation_tier1": ablation,
        "slices_stacked": {
            "has_speech": slice_of(speech),
            "no_speech": slice_of(~speech),
            "clip_full_10s": slice_of(full_clip),
            "clip_shorter_than_10s": slice_of(~full_clip),
        },
        "conformal": {
            "target": 0.9,
            "calibrated_on": "val",
            "stacked_halfwidth": half_stacked,
            "stacked_test_coverage": coverage(y_te, ps_te, half_stacked),
            "tier1_halfwidth": half_tier1,
            "tier1_test_coverage": coverage(y_te, p1_te, half_tier1),
        },
        "ood": {
            "method": f"mean cosine distance to the {OOD_K} nearest training clips, SigLIP 2 mean",
            "threshold": ood_threshold,
            "threshold_rule": f"{OOD_QUANTILE:.0%} quantile of validation distances",
            "test_flagged_share": float((d_te > ood_threshold).mean()),
        },
        "latency_ms": {
            "fusion_step_p50": statistics.median(fusion_ms),
            "fusion_step_p95": fusion_ms[int(0.95 * (len(fusion_ms) - 1))],
            "embeddings_stage_p50": statistics.median(embed_ms),
            "embeddings_stage_p95": embed_ms[int(0.95 * (len(embed_ms) - 1))],
            "embeddings_clips": len(embed_ms),
        },
        "cost_inr_per_video": 0.0,
        "cost_note": "CPU only, no API calls",
    }
    out_dir = MODELS / version
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "weights.npz").write_bytes(buffer.getvalue())
    np.savez(
        out_dir / "norm.npz",
        audio_mean=audio_mean,
        audio_std=audio_std,
        ood_bank=bank.astype(np.float16),
    )
    (out_dir / "meta.json").write_text(
        json.dumps(
            {
                "model_version": version,
                "embed_version": EMBED_VERSION,
                "tier0_version": tier0.version,
                "hidden": config["hidden"],
                "attn": ATTN,
                "members": MEMBERS,
                "blend_weight_tier1": blend,
                "conformal_halfwidth": half_stacked,
                "ood_k": OOD_K,
                "ood_threshold": ood_threshold,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (MODELS / "LATEST").write_text(version, encoding="utf-8")
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "tier1.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["tiers"], indent=1))
    print("blend", blend, "conformal", result["conformal"], "ood", result["ood"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
