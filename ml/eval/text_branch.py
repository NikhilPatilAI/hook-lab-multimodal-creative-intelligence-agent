"""Script Doctor's scorer: how well does the served Tier 1 model rank hooks from text alone?

Script Doctor (spec F3) scores a pasted hook before anything is filmed, so only the text branch
of the fusion model can run: frames and audio are masked. The model was trained with whole
modalities dropped at random, so this is a valid way to run it, but it has to be measured. On
the frozen SnapUGC splits this script measures:

* the text branch on the stored text embeddings (speech and on-screen text of the first 5 s),
  next to the full stacked model on the same test rows;
* the input Script Doctor actually sends: the opening speech alone, as ``speech: ...``,
  re-embedded with the served E5 model, with SROCC, a 90% split conformal half width
  calibrated on val, and test coverage (the video interval does not apply to text scores);
* the null-edit margin: how far the members move when a hook changes only in case or
  punctuation; a rewrite is called better only when every member gains more than this;
* how the plain hook features went with the label on train hooks (descriptions, not causes);
* the language mix of the training hooks, so Hinglish and Devanagari support is stated
  honestly;
* that re-embedding a stored hook reproduces the stored embedding (the serving path matches
  training).

Writes ``evals/results/text_branch.json`` and ``text_branch.md``.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from hooklab_core.config import Settings
from hooklab_core.dataset.snapugc import read_labels
from hooklab_core.modeling.conformal import conformal_halfwidth, coverage
from hooklab_core.modeling.embeddings import hook_text
from hooklab_core.modeling.fusion import ensemble_forward, prepare_inputs
from hooklab_core.modeling.metrics import summarize
from hooklab_core.modeling.tier1 import load_tier1
from hooklab_core.perception.romanize import has_devanagari
from hooklab_core.perception.schema import Timeline
from hooklab_core.retrieval.embed import load_embedder
from hooklab_core.script.calibration import CALIBRATION_PATH
from hooklab_core.script.features import (
    FEATURES,
    features,
    hindi_share,
    opening_speech,
    scoring_text,
    words,
)

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "snapugc"
SPLITS = ROOT / "ml" / "splits" / "snapugc_v1"
MODELS = ROOT / "data" / "models"
RESULTS = ROOT / "evals" / "results"
SEED = 20261212
RESAMPLES = 1000
NULL_QUANTILE = 0.95
HINGLISH_SHARE = 0.3
HOOK_WORDS_QUANTILE = 0.75
_PUNCT = re.compile(r"[^\w\sऀ-ॿ']")

F64 = NDArray[np.float64]
Row = tuple[str, Any, float, Timeline]


def null_edits(text: str) -> list[str]:
    """The same hook with only case or punctuation changed."""
    stripped = " ".join(_PUNCT.sub(" ", text).split())
    edits = {text.lower(), stripped, stripped.rstrip() + "."}
    edits.discard(text)
    return sorted(e for e in edits if e.strip())


def _rows(split: str, labels: dict[str, float], *, need_embedding: bool) -> list[Row]:
    excluded = set((SPLITS / "excluded.txt").read_text(encoding="utf-8").split())
    out: list[Row] = []
    for vid in (SPLITS / f"{split}.txt").read_text(encoding="utf-8").split():
        emb = DATA / "embeddings" / f"{vid}.npz"
        tl = DATA / "timelines" / f"{vid}.json"
        if vid in excluded or not tl.exists() or (need_embedding and not emb.exists()):
            continue
        clip = None
        if emb.exists():
            with np.load(emb) as d:
                visual = d["visual"].astype(np.float32)
                audio = d["audio"].astype(np.float32)
                text = d["text"].astype(np.float32)
            clip = (visual, audio if audio.size else None, text if text.size else None)
        timeline = Timeline.model_validate_json(tl.read_text(encoding="utf-8"))
        out.append((vid, clip, labels[vid] * 100, timeline))
    return out


def _mean_diff(y: F64, on: NDArray[np.bool_]) -> dict[str, Any]:
    rng = np.random.default_rng(SEED)
    with_, without = y[on], y[~on]
    diffs = []
    for _ in range(RESAMPLES):
        a = rng.choice(with_, size=len(with_))
        b = rng.choice(without, size=len(without))
        diffs.append(a.mean() - b.mean())
    low, high = np.percentile(diffs, [2.5, 97.5])
    return {
        "n_with": int(on.sum()),
        "n_without": int((~on).sum()),
        "mean_with": float(with_.mean()) if len(with_) else None,
        "mean_without": float(without.mean()) if len(without) else None,
        "diff": float(with_.mean() - without.mean()) if len(with_) else None,
        "diff_ci_low": float(low) if len(with_) else None,
        "diff_ci_high": float(high) if len(with_) else None,
    }


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    scorer = load_tier1(MODELS / "tier1", MODELS / "tier0")
    if scorer is None:
        raise SystemExit("no Tier 1 model installed (make weights or make train-tier1)")
    embedder = load_embedder(Settings())
    if embedder is None:
        raise SystemExit("the E5 text model is not available (allow model downloads once)")
    labels = {
        r.id: r.ecr for r in read_labels(DATA / "raw" / "train_data.csv") if r.ecr is not None
    }
    train = _rows("train", labels, need_embedding=False)
    val = _rows("val", labels, need_embedding=True)
    test = _rows("test", labels, need_embedding=True)

    def embed(texts: list[str]) -> NDArray[np.float32]:
        out: list[list[float]] = []
        for i in range(0, len(texts), 32):
            out.extend(embedder.embed_passages(texts[i : i + 32]))
        return np.asarray(out, dtype=np.float32)

    def members_for(texts: list[str]) -> F64:
        return scorer.text_member_scores(embed(texts)).astype(np.float64)

    # 1. The text branch on the stored embeddings, next to the full stacked model.
    stored = [r for r in test if r[1][2] is not None]
    m_stored = scorer.text_member_scores(np.stack([r[1][2] for r in stored])).astype(np.float64)
    y_stored = np.array([r[2] for r in stored])
    x_full = prepare_inputs(
        [r[1] for r in stored],
        audio_mean=scorer._audio_mean,
        audio_std=scorer._audio_std,
    )
    p1_full = ensemble_forward(scorer._members, x_full).astype(np.float64)
    p0 = scorer.tier0.predict([r[3] for r in stored]).astype(np.float64)
    full = np.clip(scorer.blend * p1_full + (1 - scorer.blend) * p0, 0, 100)
    print(f"stored text rows: test {len(stored)}", flush=True)

    # Re-embedding the stored hook text reproduces the stored embedding.
    hooks = [hook_text(r[3]) or "" for r in stored]
    again = embed(hooks)
    stored_vecs = np.stack([r[1][2] for r in stored])
    cos = np.sum(again * stored_vecs, axis=1) / (
        np.linalg.norm(again, axis=1) * np.linalg.norm(stored_vecs, axis=1)
    )

    # 2. What Script Doctor sends: the opening speech alone.
    def speech_rows(rows: list[Row]) -> tuple[list[str], F64]:
        texts, ys = [], []
        for r in rows:
            speech = opening_speech(r[3])
            if speech:
                texts.append(scoring_text(speech))
                ys.append(r[2])
        return texts, np.array(ys)

    va_texts, y_va = speech_rows(val)
    te_texts, y_te = speech_rows(test)
    m_va, m_te = members_for(va_texts), members_for(te_texts)
    p_va, p_te = m_va.mean(axis=0), m_te.mean(axis=0)
    half = conformal_halfwidth(y_va - p_va, alpha=0.1)
    print(f"speech rows: val {len(va_texts)}, test {len(te_texts)}", flush=True)

    sd_cov = coverage(y_te, p_te, half)
    rng = np.random.default_rng(SEED)
    pairs = rng.integers(0, len(te_texts), size=(5000, 2))
    pairs = pairs[pairs[:, 0] != pairs[:, 1]]
    diffs = m_te[:, pairs[:, 0]] - m_te[:, pairs[:, 1]]
    agree = float(np.mean(np.all(diffs > 0, axis=0) | np.all(diffs < 0, axis=0)))

    # 3. The null-edit margin.
    base_idx, edited = [], []
    for i, text in enumerate(te_texts):
        speech = text.removeprefix("speech: ")
        for e in null_edits(speech):
            base_idx.append(i)
            edited.append(scoring_text(e))
    m_null = members_for(edited)
    moves = np.abs(m_null - m_te[:, base_idx]).max(axis=0)
    margin = float(np.quantile(moves, NULL_QUANTILE))

    # 4. Features on train hooks, and 5. the language mix.
    tr_speech = [(opening_speech(r[3]), r[2]) for r in train]
    tr_speech = [(s, y) for s, y in tr_speech if s]
    y_tr = np.array([y for _s, y in tr_speech])
    feats = [features(s) for s, _y in tr_speech]
    assoc = {
        name: {"label": label, **_mean_diff(y_tr, np.array([f[name] for f in feats]))}
        for name, label in FEATURES.items()
    }
    word_counts = np.array([len(words(s)) for s, _y in tr_speech])
    hook_words = int(np.ceil(np.quantile(word_counts, HOOK_WORDS_QUANTILE)))
    devanagari = sum(1 for s, _y in tr_speech if has_devanagari(s))
    hinglish = sum(
        1 for s, _y in tr_speech if not has_devanagari(s) and hindi_share(s) >= HINGLISH_SHARE
    )

    result: dict[str, Any] = {
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "model_version": scorer.version,
        "stored_text": {
            "input": "speech and on-screen text of the first 5 s (stored embeddings)",
            "text_only": summarize(y_stored, m_stored.mean(axis=0), resamples=RESAMPLES),
            "full_stacked_same_rows": summarize(y_stored, full, resamples=RESAMPLES),
            "reembed_cosine_min": float(cos.min()),
            "reembed_cosine_median": float(np.median(cos)),
        },
        "script_doctor": {
            "input": "opening speech alone, as 'speech: ...', embedded with the served E5",
            "rows": {"val": len(va_texts), "test": len(te_texts)},
            "test": summarize(y_te, p_te, resamples=RESAMPLES),
            "conformal": {"alpha": 0.1, "halfwidth": half, "test_coverage": sd_cov},
            "prediction_spread": {
                "test_min": float(p_te.min()),
                "test_max": float(p_te.max()),
                "test_std": float(p_te.std()),
            },
            "members_agree_on_order_of_random_pairs": agree,
            "null_edit_margin": {
                "quantile": NULL_QUANTILE,
                "edits": "lowercase, punctuation removed, punctuation removed plus a full stop",
                "n": len(edited),
                "margin": margin,
                "median_move": float(np.median(moves)),
            },
        },
        "train_features": {"rows": len(tr_speech), "associations": assoc},
        "train_words_in_first_5s": {
            "median": float(np.median(word_counts)),
            "quantile": HOOK_WORDS_QUANTILE,
            "hook_words": hook_words,
        },
        "train_language_mix": {
            "rows_with_speech": len(tr_speech),
            "devanagari": devanagari,
            "roman_hinglish": hinglish,
            "hinglish_threshold": HINGLISH_SHARE,
        },
    }
    # What the served Script Doctor reads: tied to this model version, so a retrained model
    # shows no Script Doctor score until this script runs again.
    calibration = {
        "model_version": scorer.version,
        "measured_at": result["measured_at"],
        "halfwidth": half,
        "test_coverage": sd_cov,
        "srocc": result["script_doctor"]["test"]["srocc"],
        "margin": margin,
        "hook_words": hook_words,
        "train_hooks": len(tr_speech),
        "train_devanagari": devanagari,
        "train_roman_hinglish": hinglish,
        "features": {
            name: {k: a[k] for k in ("n_with", "diff", "diff_ci_low", "diff_ci_high")}
            for name, a in assoc.items()
        },
    }
    CALIBRATION_PATH.write_text(json.dumps(calibration, indent=2) + "\n", encoding="utf-8")
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "text_branch.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    def row(name: str, s: dict[str, Any]) -> str:
        r = s["srocc"]
        ci = f"{r['value']:.3f} [{r['ci_low']:.3f}, {r['ci_high']:.3f}]"
        return f"| {name} | {s['n']} | {ci} | {s['rmse']['value']:.1f} |"

    sd = result["script_doctor"]
    st = result["stored_text"]
    md = [
        "# Text branch (Script Doctor's scorer)",
        "",
        f"Measured {result['measured_at'][:10]} with `{scorer.version}` on the SnapUGC test "
        "split. Frames and audio are masked; the model was trained with whole modalities "
        "dropped, so this is a valid way to run it.",
        "",
        "| Input | Test rows | SROCC [95% CI] | RMSE |",
        "|---|---|---|---|",
        row("Script Doctor: opening speech alone, re-embedded", sd["test"]),
        row("Text branch: stored speech plus on-screen text", st["text_only"]),
        row("Full stacked model (video), same rows as above", st["full_stacked_same_rows"]),
        "",
        f"* 90% conformal half width for Script Doctor scores (val): {half:.1f} rank points; "
        f"test coverage {sd['conformal']['test_coverage'] * 100:.1f}%.",
        f"* Script Doctor predictions span {p_te.min():.1f} to {p_te.max():.1f} "
        f"(std {p_te.std():.1f}); the members agree on the order of two random test hooks "
        f"{agree * 100:.1f}% of the time.",
        f"* Null-edit margin: the {NULL_QUANTILE:.0%} quantile of the largest member move "
        f"under case and punctuation edits is {margin:.2f} rank points (median "
        f"{sd['null_edit_margin']['median_move']:.2f}, {len(edited)} edits).",
        f"* Re-embedding a stored hook gives cosine {st['reembed_cosine_median']:.4f} median "
        f"({st['reembed_cosine_min']:.4f} min) to the stored embedding.",
        f"* Training hooks with speech: {len(tr_speech)}; in Devanagari {devanagari}; in Roman "
        f"Hinglish (at least {HINGLISH_SHARE:.0%} Hindi words) {hinglish}.",
        f"* Words in the first 5 s of speech (train): median {np.median(word_counts):.0f}; "
        f"Script Doctor scores the opening {hook_words} words (the "
        f"{HOOK_WORDS_QUANTILE:.0%} quantile).",
        "",
        "Train hooks with and without each feature (mean label, difference with 95% bootstrap "
        "CI). Descriptions of the data, not causes.",
        "",
        "| Feature | With | Without | Difference [95% CI] |",
        "|---|---|---|---|",
    ]
    for a in assoc.values():
        if a["n_with"] == 0:
            md.append(f"| {a['label']} | 0 | {a['n_without']} | no train hooks |")
            continue
        md.append(
            f"| {a['label']} | {a['n_with']} ({a['mean_with']:.1f}) | {a['n_without']} "
            f"({a['mean_without']:.1f}) | {a['diff']:+.1f} [{a['diff_ci_low']:+.1f}, "
            f"{a['diff_ci_high']:+.1f}] |"
        )
    (RESULTS / "text_branch.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
