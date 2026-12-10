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
