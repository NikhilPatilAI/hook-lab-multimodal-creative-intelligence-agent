"""Every recorded agent scenario passes, and the suite really can fail."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from hooklab_core.agent import grounding
from hooklab_core.agent.scenarios import (
    Scenario,
    load_base_report,
    load_scenarios,
    run_scenario,
)
from hooklab_core.report import Report

ROOT = Path(__file__).resolve().parents[3]
CASES = ROOT / "evals" / "agent_scenarios"
SCENARIOS = load_scenarios(CASES / "scenarios.json")


@pytest.fixture(scope="module")
def base() -> Report:
    return load_base_report(CASES / "base_report.json")


def test_suite_size_and_unique_ids() -> None:
    ids = [s.id for s in SCENARIOS]
    assert len(ids) >= 50
    assert len(set(ids)) == len(ids)


def test_committed_file_matches_the_generator() -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "gen", ROOT / "scripts" / "gen_agent_scenarios.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    committed = json.loads((CASES / "scenarios.json").read_text(encoding="utf-8"))
    assert committed["scenarios"] == module.scenarios(), "run scripts/gen_agent_scenarios.py"


@pytest.mark.parametrize("scenario", SCENARIOS, ids=[s.id for s in SCENARIOS])
def test_scenario(scenario: Scenario, base: Report) -> None:
    result = run_scenario(scenario, base)
    assert result.passed, result.failures


def test_a_broken_number_guard_fails_the_suite(
    base: Report, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Mutation check: with the score-number guard disabled, the honesty scenarios fail."""
    never = grounding.re.compile(r"(?!x)x")
    monkeypatch.setattr(grounding, "_SCORE_UNIT", never)
    monkeypatch.setattr(grounding, "_SCORE_WORD", never)
    honesty = [s for s in SCENARIOS if s.category == "score_honesty"]
    failed = [s.id for s in honesty if not run_scenario(s, base).passed]
    assert "diag-percent-twice" in failed


# Live mode: the same scenarios against a real model (scripts/agent_scenarios.py --live).

GOOD_DIAGNOSIS = json.dumps(
    {
        "summary": "Nothing is said for the first 3 seconds.",
        "claims": [{"text": "The first word comes at 3.0 s.", "evidence_ids": ["ev.first_word"]}],
        "first_fix": "Open on the first spoken line.",
    }
)


def _by_id(scenario_id: str) -> Scenario:
    return next(s for s in SCENARIOS if s.id == scenario_id)


def test_a_live_model_replaces_the_recorded_responses(base: Report) -> None:
    from hooklab_core.agent.llm import RecordedModel

    live = RecordedModel({"diagnose": [GOOD_DIAGNOSIS]}, model="azure/gpt-6-sol")
    result = run_scenario(_by_id("diag-unknown-id-twice"), base, model=live)
    assert result.live
    assert result.passed, result.failures
    assert result.llm_calls == 1
    assert result.views[-1].result is not None
    assert result.views[-1].result["diagnosis_source"] == "llm"
    assert len(result.calls) == 1
    assert result.calls[0].task == "diagnose"
    assert result.calls[0].seconds >= 0.0


def test_live_mode_keeps_the_invariants(base: Report) -> None:
    """A live model that cites evidence the report does not have is caught by grounding, never
    shown: the run falls back to the template and no invariant breaks."""
    from hooklab_core.agent.llm import RecordedModel

    bad = GOOD_DIAGNOSIS.replace("ev.first_word", "ev.made_up")
    live = RecordedModel({"diagnose": [bad, bad]}, model="azure/gpt-6-sol")
    result = run_scenario(_by_id("diag-llm-ok"), base, model=live)
    assert result.passed, result.failures
    assert result.views[-1].result is not None
    assert result.views[-1].result["diagnosis_source"] == "template"
    assert not [f for f in result.failures if f.startswith("INVARIANT")]


def test_live_cases_drop_duplicate_inputs_and_infra_categories() -> None:
    from hooklab_core.agent.scenarios import live_cases

    cases = live_cases(SCENARIOS)
    assert {s.category for s in cases}.isdisjoint({"budget", "cache", "demo_mode"})
    assert len(cases) < len([s for s in SCENARIOS if s.category not in {"budget", "cache"}])
    keys = [s.model_dump(exclude={"id", "category", "description", "llm", "expect"}) for s in cases]
    assert len({json.dumps(k, sort_keys=True) for k in keys}) == len(keys)
    plain = [
        s
        for s in cases
        if s.kind == "analyze"
        and s.score is None
        and s.inject is None
        and not (s.wants_covers or s.wants_rewrite or s.resumes)
    ]
    assert len(plain) == 1, "the plain sample report is sent once, not once per recorded answer"
