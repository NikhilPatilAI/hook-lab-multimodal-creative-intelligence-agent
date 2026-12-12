"""Render RESULTS.md from eval output (spec D8). Every number comes from evals/results/*.json;
a tier that has not been run reads ``TBD (run make eval)``, never an estimate."""

from __future__ import annotations

from typing import Any

TBD = "TBD (run make eval)"


def _ci(m: dict[str, Any] | None, digits: int = 3) -> str:
    if not m or m.get("value") is None:
        return TBD
    return f"{m['value']:.{digits}f} [{m['ci_low']:.{digits}f}, {m['ci_high']:.{digits}f}]"


def _row(name: str, t: dict[str, Any] | None) -> str:
    if t is None:
        return f"| {name} | {TBD} | {TBD} | {TBD} | {TBD} | {TBD} |"
    if "srocc" not in t:
        rmse = f"{t['rmse']:.2f}" if "rmse" in t else TBD
        return f"| {name} | {t.get('n', '')} | n/a (constant) | n/a | n/a | {rmse} |"
    return (
        f"| {name} | {t['n']} | {_ci(t['srocc'])} | {_ci(t['krcc'])} | {_ci(t['plcc'])} "
        f"| {_ci(t['rmse'], 2)} |"
    )


def _tier1_section(t1: dict[str, Any]) -> list[str]:
    conf, lat, ood = t1["conformal"], t1["latency_ms"], t1["ood"]
    rows = t1["rows"]
    lines = [
        "## Tier 1: embedding fusion, stacked with Tier 0",
        "",
        f"Model `{t1['model_version']}` stacked on `{t1['stacked_with']}`, measured "
        f"{t1['measured_at']}. Rows: train {rows['train']}, val {rows['val']}, test "
        f"{rows['test']}; {t1['missing_embeddings']} clips without embeddings. "
        f"{t1['members']} seeds averaged, hidden size {t1['config']['hidden']}, ranking loss "
        f"weight {t1['config']['rank_weight']}. Stack weight on Tier 1: "
        f"{t1['blend_weight_tier1']:.2f}, chosen on val.",
        "",
        "### What each modality adds (test, Tier 1 alone, modality masked at inference)",
        "",
        "| Modality | Present in test | SROCC without it | SROCC with it alone "
        "| Mean change when removed (rank points) |",
        "|---|---|---|---|---|",
    ]
    for name, a in t1["modality_ablation_tier1"].items():
        alone = f"{a['srocc_alone']:.3f}" if a.get("srocc_alone") is not None else "n/a"
        change = (
            f"{a['mean_abs_change_when_removed']:.1f}"
            if a.get("mean_abs_change_when_removed") is not None
            else "n/a"
        )
        lines.append(
            f"| {name} | {a['present_in_test']} | {a['srocc_without']:.3f} | {alone} | {change} |"
        )
    lines += ["", "### Slices (Tier 0 + Tier 1)", "", "| Slice | n | SROCC | KRCC | PLCC | RMSE |"]
    lines.append("|---|---|---|---|---|---|")
    lines += _slices(t1.get("slices_stacked", {}))
    lines += [
        "",
        "### Interval, out of distribution, speed and cost (Tier 0 + Tier 1)",
        "",
        f"* 90% split conformal interval: plus or minus {conf['stacked_halfwidth']:.1f} rank "
        f"points, calibrated on val; coverage on test {conf['stacked_test_coverage']:.1%} "
        f"(Tier 1 alone: plus or minus {conf['tier1_halfwidth']:.1f}, "
        f"{conf['tier1_test_coverage']:.1%}).",
        f"* Out of distribution: kNN cosine distance in SigLIP 2 space above "
        f"{ood['threshold']:.3f} ({ood['threshold_rule']}); "
        f"{ood['test_flagged_share']:.1%} of test videos flagged.",
        f"* Embeddings stage (frames, audio, text, one video, laptop CPU, "
        f"{lat['embeddings_clips']} clips): p50 {lat['embeddings_stage_p50']:.0f} ms, "
        f"p95 {lat['embeddings_stage_p95']:.0f} ms. Fusion step: p50 "
        f"{lat['fusion_step_p50']:.2f} ms, p95 {lat['fusion_step_p95']:.2f} ms.",
        f"* Cost per video: Rs {t1['cost_inr_per_video']:.2f} (no API calls).",
        "",
    ]
    return lines


def _slices(slices: dict[str, Any]) -> list[str]:
    out = []
    for name, s in slices.items():
        if "srocc" in s:
            out.append(_row(name, s))
        else:
            out.append(f"| {name} | {s['n']} | too few to score (under 30) | | | |")
    return out


def _unscored(rows: list[dict[str, Any]]) -> str:
    missed = [r for r in rows if r.get("score") is None]
    if not missed:
        return "Every attempted video was scored."
    refused = sum("ContentPolicy" in (r.get("error") or "") for r in missed)
    malformed = sum((r.get("error") or "").startswith(("bad answer", "not JSON")) for r in missed)
    other = len(missed) - refused - malformed
    parts = []
    if refused:
        parts.append(f"{refused} refused by the provider's content filter")
    if malformed:
        parts.append(f"{malformed} with no valid answer after a retry")
    if other:
        parts.append(f"{other} other API errors")
    return f"Unscored: {', '.join(parts)}. They are left out of the metrics, not guessed."


def _zeroshot_section(z: dict[str, Any]) -> list[str]:
    budget = " (stopped by the budget cap)" if z.get("stopped_by_budget") else ""
    return [
        "## Zero-shot API baseline",
        "",
        f"`{z['model']}` was shown {z['frames_per_video']} frames from the first 5 s plus the "
        "transcript, on-screen text and title of that window, with a fixed rubric asking for an "
        f"integer from 0 to 100 (`ml/eval/zeroshot.py`, measured {z['measured_at']}). It scored "
        f"{z['videos_scored']} of {z['test_videos_eligible']} test videos"
        f"{budget}. This number is an evaluation baseline only: it is never shown to a creator.",
        "",
        f"* Cost: Rs {z['spent_inr']:.2f} in all, Rs {z['mean_cost_per_video_inr']:.3f} per "
        f"video, under a hard cap of Rs {z['budget_cap_inr']:.0f}.",
        f"* Latency: median {z['median_latency_s']:.1f} s per video (one API call).",
        f"* {_unscored(z.get('rows', []))}",
        "",
    ]


def _tier2_section(t2: dict[str, Any]) -> list[str]:
    gain = t2["srocc_gain_from_tier2_paired"]
    conf = t2["conformal"]
    cfg = t2["tier2_config"]
    measurable = gain["ci_low"] > 0
    verdict = (
        "Tier 2 adds a measurable gain: the interval is above zero."
        if measurable
        else "no measurable gain: the interval includes zero, so the served stack stays "
        "Tier 0 + Tier 1."
    )
    seconds = t2.get("gpu_seconds_per_video")
    lines = [
        "## Tier 2: fine-tuned vision language model",
        "",
        f"`{cfg['model']}` with LoRA (rank {cfg.get('lora_rank')}, learning rate "
        f"{cfg.get('lr')}, chosen on the train holdout), a regression head on mean-pooled "
        f"hidden states, trained on {t2.get('tier2_device')} (ADR 0016), measured "
        f"{t2['measured_at']}. Weight on Tier 2 in the three-tier stack: "
        f"{t2['blend_weight_tier2']:.2f}, chosen on val.",
        "",
        f"* Paired gain in SROCC from adding Tier 2 (same test rows, 1,000 resamples): "
        f"{gain['value']:+.3f} [{gain['ci_low']:+.3f}, {gain['ci_high']:+.3f}]. {verdict}",
        f"* 90% split conformal interval with Tier 2: plus or minus "
        f"{conf['stacked_halfwidth']:.1f} rank points, coverage on test "
        f"{conf['stacked_test_coverage']:.1%}.",
    ]
    if seconds is not None:
        lines.append(f"* Inference: {seconds:.2f} GPU seconds per video on the training GPU.")
    lines.append("")
    return lines


def render_results(
    tier0: dict[str, Any] | None,
    tier1: dict[str, Any] | None = None,
    zeroshot: dict[str, Any] | None = None,
    tier2: dict[str, Any] | None = None,
) -> str:
    tiers = (tier0 or {}).get("tiers", {})
    tiers2 = (tier2 or {}).get("tiers", {})
    tiers1 = (tier1 or {}).get("tiers", {})
    zs_metrics = (zeroshot or {}).get("metrics")
    zs_row = zs_metrics if isinstance(zs_metrics, dict) else None
    lines = [
        "# Results",
        "",
        "Generated by `make eval` from `evals/results/*.json`. Do not edit by hand.",
        "",
        "The SnapUGC label is rank-normalised by its authors, so every score here is a **rank "
        "among Spotlight videos** on a 0 to 100 scale, not a share of viewers who keep watching "
        "(ADR 0010). Intervals are 95% bootstrap intervals over 1,000 resamples of the test set.",
        "",
        "## Test split (snapugc_v1)",
        "",
        "| Model | n | SROCC | KRCC | PLCC | RMSE (rank points) |",
        "|---|---|---|---|---|---|",
        _row("Tier 0: LightGBM on 42 hook features", tiers.get("tier0_lightgbm")),
        _row("Baseline: metadata only (title, description)", tiers.get("baseline_metadata_only")),
        _row("Baseline: training median", tiers.get("baseline_train_median")),
        _row("Tier 1: embedding fusion", tiers1.get("tier1_fusion")),
        _row("Tier 0 + Tier 1, stacked (served)", tiers1.get("stacked_tier0_tier1")),
        _row("Tier 2: fine-tuned VLM", tiers2.get("tier2_alone")),
        *(
            [_row("Tier 0 + Tier 1 + Tier 2, stacked", tiers2["stacked_tier0_tier1_tier2"])]
            if "stacked_tier0_tier1_tier2" in tiers2
            else []
        ),
        _row("Zero-shot API baseline", zs_row),
        "",
    ]
    if tier0 is None:
        lines += ["No eval has run yet.", ""]
        return "\n".join(lines)

    rows = tier0["rows"]
    lines += [
        f"Model `{tier0['model_version']}`, measured {tier0['measured_at']}. Rows: train "
        f"{rows['train']}, val {rows['val']}, test {rows['test']}; "
        f"{tier0['excluded_duplicates']} near-duplicate excluded, "
        f"{tier0['missing_timelines']} clips without a timeline.",
        "",
        "## Slices (Tier 0)",
        "",
        "| Slice | n | SROCC | KRCC | PLCC | RMSE |",
        "|---|---|---|---|---|---|",
    ]
    lines += _slices(tier0.get("slices", {}))
    conf = tier0["conformal"]
    lat = tier0["latency_ms_model_step"]
    lines += [
        "",
        "## Interval, speed and cost (Tier 0)",
        "",
        f"* 90% split conformal interval: plus or minus {conf['halfwidth']:.1f} rank points, "
        f"calibrated on val; coverage on test {conf['test_coverage']:.1%}.",
        f"* Model step latency (features and predict, one video, CPU): p50 {lat['p50']:.2f} ms, "
        f"p95 {lat['p95']:.2f} ms. Perception time is measured separately "
        "(`evals/results/perception_timings.md`).",
        f"* Cost per video: Rs {tier0['cost_inr_per_video']:.2f} (no API calls).",
        "",
        "## What drives Tier 0 (mean absolute TreeSHAP on test)",
        "",
    ]
    lines += [f"* `{name}`: {value:.2f}" for name, value in tier0["shap_mean_abs_top10"]]
    lines.append("")
    if tier1 is not None:
        lines += _tier1_section(tier1)
    if tier2 is not None:
        lines += _tier2_section(tier2)
    if zeroshot is not None:
        lines += _zeroshot_section(zeroshot)
    lines += [
        "## Protocol differences from published SnapUGC results",
        "",
        "* Published results (VQualA 2025 EVQA-SnapUGC, arXiv 2508.02516) use the official "
        "split and the full set. Ours is a 2,010-clip subset of the links still alive (32%), "
        "split by a hash of the id, first 10 s only. Numbers are not directly comparable.",
        "",
    ]
    return "\n".join(lines)
