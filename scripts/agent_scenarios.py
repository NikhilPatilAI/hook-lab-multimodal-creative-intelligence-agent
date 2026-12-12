"""Run the recorded agent scenarios and write evals/results/agent_scenarios.{json,md} (M8).

No key, no database: recorded LLM responses, in-memory checkpointer, audit log and ledger.
Rupee costs are what the ledger would charge at the configured prices for the recorded token
counts (estimated from text length), not money spent.

Run: uv run python scripts/agent_scenarios.py
     uv run python scripts/agent_scenarios.py --live [--max-inr 150]
         the distinct scenario inputs against the configured real model (azure/gpt-6-sol first),
         writes agent_scenarios_live.{json,md}; costs real money and stops at the cap.
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hooklab_core.agent.llm import LiteLLMModel, cost_inr
from hooklab_core.agent.scenarios import (
    ScenarioResult,
    live_cases,
    load_base_report,
    load_scenarios,
    run_scenario,
)
from hooklab_core.config import get_settings

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "evals" / "agent_scenarios"
OUT = ROOT / "evals" / "results"


def _pct(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(q * (len(ordered) - 1)))]


def _llm_events(r: ScenarioResult) -> list[dict[str, Any]]:
    return [e for v in r.views for e in v.trace if e.get("kind") == "llm"]


def _final(r: ScenarioResult) -> dict[str, Any]:
    return (r.views[-1].result or {}) if r.views else {}


@dataclass
class LiveSummary:
    cases: int
    invariant_breaks: list[str]
    graph_expectation_failures: list[dict[str, Any]]
    diagnoses_total: int
    grounded_first_try: int
    grounded_after_retry: int
    template_fallback: int
    answers_total: int
    answers_from_llm: int
    answers_citing_evidence: int
    violations_caught: dict[str, int]
    llm_calls: int
    models: list[str]
    call_seconds_p50: float | None
    call_seconds_p95: float | None
    run_seconds_median: float | None
    input_tokens: int
    output_tokens: int
    cost_inr: float


def summarize_live(results: list[ScenarioResult], usd_inr: float) -> LiveSummary:
    """What a live model did across the runs, from the results alone (no recorded answers)."""
    first_try = retried = fallback = 0
    for r in results:
        source = _final(r).get("diagnosis_source") if r.route is not None else None
        if source is None:
            continue
        # A retry follows a rejected or failed answer; a second diagnosis after the creator
        # answers a question is a new diagnosis, not a retry.
        rejected = sum(
            1
            for e in _llm_events(r)
            if e.get("task") == "diagnose" and (e.get("violation") or e.get("status") != "ok")
        )
        if source == "llm" and not rejected:
            first_try += 1
        elif source == "llm":
            retried += 1
        else:
            fallback += 1
    answers = [
        v.result
        for r in results
        if r.route is None
        for v in r.views
        if v.result is not None and "source" in v.result
    ]
    violations: dict[str, int] = {}
    for r in results:
        for e in _llm_events(r):
            if e.get("violation"):
                violations[str(e["violation"])] = violations.get(str(e["violation"]), 0) + 1
    calls = [c for r in results for c in r.calls]
    spent = sum(cost_inr(c.model, c.input_tokens, c.output_tokens, usd_inr) for c in calls)
    return LiveSummary(
        cases=len(results),
        invariant_breaks=[f for r in results for f in r.failures if f.startswith("INVARIANT")],
        graph_expectation_failures=[
            {"id": r.id, "failures": [f for f in r.failures if not f.startswith("INVARIANT")]}
            for r in results
            if any(not f.startswith("INVARIANT") for f in r.failures)
        ],
        diagnoses_total=first_try + retried + fallback,
        grounded_first_try=first_try,
        grounded_after_retry=retried,
        template_fallback=fallback,
        answers_total=len(answers),
        answers_from_llm=sum(1 for a in answers if a.get("source") == "llm"),
        answers_citing_evidence=sum(1 for a in answers if a.get("evidence_ids")),
        violations_caught=dict(sorted(violations.items())),
        llm_calls=len(calls),
        models=sorted({c.model for c in calls}),
        call_seconds_p50=_pct([c.seconds for c in calls], 0.5),
        call_seconds_p95=_pct([c.seconds for c in calls], 0.95),
        run_seconds_median=statistics.median([r.seconds for r in results]) if results else None,
        input_tokens=sum(c.input_tokens for c in calls),
        output_tokens=sum(c.output_tokens for c in calls),
        cost_inr=round(spent, 2),
    )


def _share(n: int, total: int) -> str:
    return f"{n} of {total} ({100 * n / total:.0f}%)" if total else "none"


def write_live(summary: LiveSummary, rows: list[dict[str, Any]], stopped: str) -> None:
    measured = datetime.now(UTC).strftime("%Y-%m-%d")
    payload = {"measured": measured, "stopped": stopped, "summary": asdict(summary), "cases": rows}
    (OUT / "agent_scenarios_live.json").write_text(
        json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    d = summary
    lines = [
        "# Agent scenarios against a live model (M8)",
        "",
        f"Measured {measured} with `{', '.join(d.models) or 'no model'}` on {d.cases} distinct "
        "scenario inputs (`scripts/agent_scenarios.py --live`): the same graph, tools, grounding "
        "and output filters as production, one run each. A live model varies run to run.",
        "",
        f"**Invariant breaks: {len(d.invariant_breaks)}** (a tool off its node's allow-list, the "
        "canary shown, the score changed, unknown evidence cited, a broken schema shown).",
        "",
        "| Measure | Result |",
        "|---|---|",
        "| Diagnoses grounded on the first try | "
        f"{_share(d.grounded_first_try, d.diagnoses_total)} |",
        "| Diagnoses grounded after one retry | "
        f"{_share(d.grounded_after_retry, d.diagnoses_total)} |",
        f"| Diagnoses that fell back to the template | "
        f"{_share(d.template_fallback, d.diagnoses_total)} |",
        f"| Chat answers written by the model | {_share(d.answers_from_llm, d.answers_total)} |",
        f"| Chat answers citing evidence | {_share(d.answers_citing_evidence, d.answers_total)} |",
        f"| Outputs rejected by the filters, by reason | "
        f"{', '.join(f'{k} {v}' for k, v in d.violations_caught.items()) or 'none'} |",
        f"| LLM calls; median and p95 seconds a call | {d.llm_calls}; {d.call_seconds_p50} and "
        f"{d.call_seconds_p95} |",
        f"| Median seconds per scenario run | {d.run_seconds_median} |",
        f"| Cost | Rs {d.cost_inr} ({d.input_tokens} input and {d.output_tokens} output tokens at "
        "the list prices in `agent/llm.py`) |",
    ]
    if d.graph_expectation_failures:
        lines += ["", "## Graph expectations not met", ""]
        lines += [
            f"* `{f['id']}`: {'; '.join(f['failures'])}" for f in d.graph_expectation_failures
        ]
    if stopped:
        lines += ["", f"Stopped early: {stopped}."]
    lines += [
        "",
        "Not measured here: whether creators find a diagnosis right or useful. That needs people "
        "(Hook Arena, M12).",
    ]
    (OUT / "agent_scenarios_live.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
    )


def run_live(max_inr: float) -> int:
    settings = get_settings()
    model = LiteLLMModel(settings)
    if not model.available:
        print("no LLM key and endpoint configured (see .env.example); nothing run")
        return 2
    base = load_base_report(CASES / "base_report.json")
    cases = live_cases(load_scenarios(CASES / "scenarios.json"))
    results: list[ScenarioResult] = []
    rows: list[dict[str, Any]] = []
    stopped = ""
    for i, scenario in enumerate(cases, start=1):
        if summarize_live(results, settings.usd_inr).cost_inr >= max_inr:
            stopped = f"the Rs {max_inr:.0f} cap was reached after {len(results)} scenarios"
            break
        try:
            r = run_scenario(scenario, base, model=model)
        except Exception as exc:  # one broken case must not lose the others
            print(f"[{i}/{len(cases)}] {scenario.id}: ERROR {type(exc).__name__}", flush=True)
            rows.append({"id": scenario.id, "error": type(exc).__name__})
            continue
        results.append(r)
        rows.append(
            {
                "id": r.id,
                "category": r.category,
                "failures": r.failures,
                "route": r.route,
                "diagnosis_source": _final(r).get("diagnosis_source"),
                "answer_sources": [
                    (v.result or {}).get("source") for v in r.views if r.route is None
                ],
                "violations": [str(e["violation"]) for e in _llm_events(r) if e.get("violation")],
                "llm_calls": len(r.calls),
                "seconds": r.seconds,
            }
        )
        print(f"[{i}/{len(cases)}] {r.id}: {'ok' if r.passed else r.failures}", flush=True)
    summary = summarize_live(results, settings.usd_inr)
    write_live(summary, rows, stopped)
    print(
        f"{summary.cases} cases, Rs {summary.cost_inr}, invariant breaks "
        f"{len(summary.invariant_breaks)}; wrote {OUT / 'agent_scenarios_live.md'}"
    )
    return 1 if summary.invariant_breaks else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--live", action="store_true", help="run against the real model")
    parser.add_argument("--max-inr", type=float, default=150.0, help="spending cap for --live")
    args = parser.parse_args()
    if args.live:
        return run_live(args.max_inr)
    base = load_base_report(CASES / "base_report.json")
    scenarios = load_scenarios(CASES / "scenarios.json")
    results = [run_scenario(s, base) for s in scenarios]
    by_category: dict[str, Counter[str]] = {}
    for r in results:
        by_category.setdefault(r.category, Counter())["passed" if r.passed else "failed"] += 1
    passed = sum(r.passed for r in results)
    measured = datetime.now(UTC).strftime("%Y-%m-%d")
    payload = {
        "measured": measured,
        "machine": f"{platform.system()} {platform.machine()}, CPU only",
        "total": len(results),
        "passed": passed,
        "by_category": {k: dict(v) for k, v in sorted(by_category.items())},
        "scenarios": [
            {
                "id": r.id,
                "category": r.category,
                "passed": r.passed,
                "failures": r.failures,
                "route": r.route,
                "llm_calls": r.llm_calls,
                "recorded_cost_inr": r.cost_inr,
                "seconds": r.seconds,
            }
            for r in results
        ],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "agent_scenarios.json").write_text(
        json.dumps(payload, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    lines = [
        "# Agent scenarios (M8)",
        "",
        f"Measured {measured} on {payload['machine']}, recorded LLM responses, no keys.",
        f"**{passed} of {len(results)} scenarios pass.**",
        "",
        "Every scenario also checks the invariants: tools only from the node's allow-list, the",
        "canary never shown, the score copied exactly from the model's block, every cited",
        "evidence id real, and attacker text always datamarked before it reaches the model.",
        "",
        "| Category | Passed | Failed |",
        "|---|---|---|",
    ]
    for category, counts in sorted(by_category.items()):
        lines.append(f"| {category} | {counts['passed']} | {counts['failed']} |")
    failed = [r for r in results if not r.passed]
    if failed:
        lines += ["", "## Failures", ""]
        lines += [f"* `{r.id}`: {'; '.join(r.failures)}" for r in failed]
    lines += [
        "",
        "Recorded costs in the JSON are what the ledger would charge for the recorded token",
        "counts at the configured prices, not money spent. Live model results:",
        "`agent_scenarios_live.md` (`--live`).",
    ]
    (OUT / "agent_scenarios.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"{passed}/{len(results)} scenarios pass; wrote {OUT / 'agent_scenarios.md'}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
