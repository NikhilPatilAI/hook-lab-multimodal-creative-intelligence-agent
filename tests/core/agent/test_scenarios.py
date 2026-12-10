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
