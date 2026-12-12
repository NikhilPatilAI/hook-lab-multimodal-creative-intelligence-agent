"""RESULTS.md is rendered only from measured eval output; anything not run reads TBD."""

from __future__ import annotations

from typing import Any

from hooklab_core.modeling.results import render_results


def _metric(v: float) -> dict[str, float]:
    return {"value": v, "ci_low": v - 0.05, "ci_high": v + 0.05}


def _tier0() -> dict[str, Any]:
    full = {
        "n": 299,
        "srocc": _metric(0.4123),
        "plcc": _metric(0.4),
        "krcc": _metric(0.28),
        "rmse": _metric(25.5),
    }
    return {
        "measured_at": "2026-12-11T19:55:00+00:00",
        "model_version": "tier0-20261211-abcd1234",
        "rows": {"train": 1400, "val": 310, "test": 299},
        "excluded_duplicates": 1,
        "missing_timelines": 0,
        "tiers": {
            "tier0_lightgbm": full,
            "baseline_metadata_only": {**full, "srocc": _metric(0.1)},
            "baseline_train_median": {"n": 299, "rmse": 28.9, "note": "x"},
        },
        "slices": {"has_speech": full, "no_speech": {"n": 12}},
        "conformal": {"target": 0.9, "halfwidth": 41.2, "test_coverage": 0.903},
        "latency_ms_model_step": {"p50": 0.8, "p95": 1.4},
        "cost_inr_per_video": 0.0,
        "shap_mean_abs_top10": [["t_first_word", 3.1], ["cuts_5s", 2.2]],
    }


def test_measured_numbers_appear_with_their_intervals() -> None:
    md = render_results(_tier0())
    assert "0.412 [0.362, 0.462]" in md
    assert "tier0-20261211-abcd1234" in md
    assert "90.3%" in md  # conformal coverage on test
    assert "t_first_word" in md


def test_tiers_not_run_are_tbd_not_numbers() -> None:
    md = render_results(_tier0())
    for row in ("Tier 1", "Tier 2", "Zero-shot API"):
        line = next(x for x in md.splitlines() if x.startswith(f"| {row}"))
        assert "TBD (run make eval)" in line


def test_a_slice_too_small_to_score_says_so() -> None:
    md = render_results(_tier0())
    line = next(x for x in md.splitlines() if x.startswith("| no_speech"))
    assert "too few" in line


def test_without_any_eval_everything_is_tbd() -> None:
    md = render_results(None)
    assert "TBD (run make eval)" in md
    assert "0." not in md.split("## ")[1]  # no number in the tier table


def test_the_score_is_described_as_a_rank() -> None:
    assert "rank" in render_results(_tier0()).lower()
    assert "% of viewers" not in render_results(_tier0())


def _tier1() -> dict[str, Any]:
    t0 = _tier0()["tiers"]["tier0_lightgbm"]
    return {
        "measured_at": "2026-12-11T23:00:00+00:00",
        "model_version": "tier1-20261211-feedbeef",
        "stacked_with": "tier0-20261211-abcd1234",
        "rows": {"train": 1400, "val": 310, "test": 299},
        "missing_embeddings": 2,
        "config": {"hidden": 64, "rank_weight": 0.05},
        "members": 5,
        "blend_weight_tier1": 0.6,
        "tiers": {
            "tier1_fusion": {**t0, "srocc": _metric(0.4567)},
            "stacked_tier0_tier1": {**t0, "srocc": _metric(0.4891)},
            "tier0_same_rows": t0,
        },
        "modality_ablation_tier1": {
            "visual": {
                "present_in_test": 299,
                "srocc_without": 0.31,
                "srocc_alone": 0.38,
                "mean_abs_change_when_removed": 6.5,
            },
            "audio": {
                "present_in_test": 280,
                "srocc_without": 0.44,
                "srocc_alone": None,
                "mean_abs_change_when_removed": 2.1,
            },
            "text": {
                "present_in_test": 150,
                "srocc_without": 0.45,
                "srocc_alone": None,
                "mean_abs_change_when_removed": None,
            },
        },
        "slices_stacked": {"has_speech": t0, "no_speech": {"n": 12}},
        "conformal": {
            "stacked_halfwidth": 37.5,
            "stacked_test_coverage": 0.913,
            "tier1_halfwidth": 39.0,
            "tier1_test_coverage": 0.9,
        },
        "ood": {"threshold": 0.31, "threshold_rule": "99% quantile", "test_flagged_share": 0.013},
        "latency_ms": {
            "fusion_step_p50": 0.9,
            "fusion_step_p95": 1.3,
            "embeddings_stage_p50": 3400.0,
            "embeddings_stage_p95": 4100.0,
            "embeddings_clips": 20,
        },
        "cost_inr_per_video": 0.0,
    }


def test_tier1_rows_and_section_come_from_tier1_json() -> None:
    md = render_results(_tier0(), _tier1())
    fusion = next(x for x in md.splitlines() if x.startswith("| Tier 1: embedding fusion"))
    stacked = next(x for x in md.splitlines() if x.startswith("| Tier 0 + Tier 1"))
    assert "0.457 [0.407, 0.507]" in fusion
    assert "0.489 [0.439, 0.539]" in stacked
    assert "tier1-20261211-feedbeef" in md
    assert "91.3%" in md  # stacked coverage
    assert "37.5" in md
    assert "| audio | 280 | 0.440 |" in md
    assert "3400 ms" in md


def test_tier2_and_zero_shot_stay_tbd_when_tier1_has_run() -> None:
    md = render_results(_tier0(), _tier1())
    for row in ("Tier 2", "Zero-shot API"):
        line = next(x for x in md.splitlines() if x.startswith(f"| {row}"))
        assert "TBD (run make eval)" in line


def _zeroshot(metrics: Any = None) -> dict[str, Any]:
    full = {
        "n": 297,
        "srocc": _metric(0.2512),
        "plcc": _metric(0.24),
        "krcc": _metric(0.17),
        "rmse": _metric(30.1),
    }
    return {
        "measured_at": "2026-12-11T14:10:00+00:00",
        "model": "azure/gpt-6-sol",
        "frames_per_video": 8,
        "test_videos_eligible": 299,
        "videos_attempted": 299,
        "videos_scored": 297,
        "spent_inr": 115.4,
        "mean_cost_per_video_inr": 0.386,
        "median_latency_s": 2.2,
        "budget_cap_inr": 150.0,
        "stopped_by_budget": False,
        "metrics": full if metrics is None else metrics,
        "rows": [
            {"score": 40, "error": None},
            {"score": None, "error": "ContentPolicyViolationError: refused"},
            {"score": None, "error": "bad answer: 'x'"},
        ],
    }


def test_zero_shot_row_and_section_come_from_zeroshot_json() -> None:
    md = render_results(_tier0(), _tier1(), _zeroshot())
    row = next(x for x in md.splitlines() if x.startswith("| Zero-shot API"))
    assert "| 297 | 0.251 [0.201, 0.301] |" in row
    assert "azure/gpt-6-sol" in md
    assert "297 of 299" in md
    assert "Rs 115.40" in md
    assert "Rs 0.386" in md
    assert "2.2 s" in md
    assert "never shown" in md
    assert "1 refused by the provider's content filter" in md
    assert "1 with no valid answer after a retry" in md


def test_a_zero_shot_run_too_small_to_rank_stays_tbd() -> None:
    md = render_results(_tier0(), _tier1(), _zeroshot(metrics="TBD: 10 scored videos"))
    row = next(x for x in md.splitlines() if x.startswith("| Zero-shot API"))
    assert "TBD (run make eval)" in row


def _tier2(low: float) -> dict[str, Any]:
    full = {
        "n": 299,
        "srocc": _metric(0.5512),
        "plcc": _metric(0.55),
        "krcc": _metric(0.39),
        "rmse": _metric(22.0),
    }
    return {
        "measured_at": "2026-12-12T18:00:00+00:00",
        "run": "run1",
        "tier2_config": {"model": "Qwen/Qwen3-VL-2B-Instruct", "lr": 0.0002, "lora_rank": 16},
        "tier2_device": "Tesla T4",
        "blend_weight_tier2": 0.35,
        "tiers": {
            "tier2_alone": full,
            "stacked_tier0_tier1_tier2": {**full, "srocc": _metric(0.6402)},
            "stacked_tier0_tier1_same_rows": {**full, "srocc": _metric(0.6143)},
        },
        "srocc_gain_from_tier2_paired": {"value": 0.026, "ci_low": low, "ci_high": 0.05},
        "conformal": {"stacked_halfwidth": 36.1, "stacked_test_coverage": 0.913},
        "gpu_seconds_per_video": 0.21,
    }


def test_tier2_rows_and_verdict_come_from_tier2_json() -> None:
    md = render_results(_tier0(), _tier1(), _zeroshot(), _tier2(low=0.004))
    alone = next(x for x in md.splitlines() if x.startswith("| Tier 2: fine-tuned VLM"))
    three = next(x for x in md.splitlines() if x.startswith("| Tier 0 + Tier 1 + Tier 2"))
    assert "| 299 | 0.551 [0.501, 0.601] |" in alone
    assert "0.640 [0.590, 0.690]" in three
    assert "Qwen/Qwen3-VL-2B-Instruct" in md
    assert "+0.026 [+0.004, +0.050]" in md
    assert "0.35" in md
    assert "Tier 2 adds a measurable gain" in md


def test_a_tier2_gain_whose_interval_crosses_zero_is_not_called_a_gain() -> None:
    md = render_results(_tier0(), _tier1(), _zeroshot(), _tier2(low=-0.01))
    assert "+0.026 [-0.010, +0.050]" in md
    assert "no measurable gain" in md
    assert "Tier 2 adds a measurable gain" not in md
