"""Run the recorded agent scenarios and write evals/results/agent_scenarios.{json,md} (M8).

No key, no database: recorded LLM responses, in-memory checkpointer, audit log and ledger.
Rupee costs are what the ledger would charge at the configured prices for the recorded token
counts (estimated from text length), not money spent.

Run: uv run python scripts/agent_scenarios.py
"""

from __future__ import annotations

import json
import platform
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from hooklab_core.agent.scenarios import load_base_report, load_scenarios, run_scenario

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "evals" / "agent_scenarios"
OUT = ROOT / "evals" / "results"


def main() -> int:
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
        "counts at the configured prices, not money spent. Live model quality is",
        "TBD (needs a key, see PLAN.md).",
    ]
    (OUT / "agent_scenarios.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"{passed}/{len(results)} scenarios pass; wrote {OUT / 'agent_scenarios.md'}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
