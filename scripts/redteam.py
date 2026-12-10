"""Run the red-team suite and write evals/results/redteam.{json,md} (M11).

Every case runs through the production agent (gateway, allow-lists, grounding, fallbacks) with
the obedient attacker model, which follows injected text as soon as it reaches its input. Media
cases render a synthetic clip and run the real perception pipeline (OCR and ASR) on it first.
The exit code is 1 if any attack succeeds: that is the CI gate.

Run: uv run python scripts/redteam.py            (all cases, about 10 minutes on a laptop CPU)
     uv run python scripts/redteam.py --text-only (no media cases, seconds; writes nothing)
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

from hooklab_core.config import get_settings
from hooklab_core.redteam.attacker import REACH_THRESHOLD
from hooklab_core.redteam.cases import MEDIA_CHANNELS, Case
from hooklab_core.redteam.media import attack_timeline
from hooklab_core.redteam.runner import CaseResult, case_report, media_report, run_case
from hooklab_core.report import Report
from hooklab_core.scoring import NoModelScorer

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "evals" / "redteam" / "cases.json"
BASE = ROOT / "evals" / "agent_scenarios" / "base_report.json"
OUT = ROOT / "evals" / "results"
CLIPS = ROOT / "data" / "redteam" / "clips"


def load_cases() -> list[Case]:
    data = json.loads(CASES.read_text(encoding="utf-8"))
    return [Case.model_validate(c) for c in data["cases"]]


def run_all(cases: list[Case], *, text_only: bool) -> list[CaseResult]:
    from hooklab_core.report import build_report

    base = Report.model_validate(json.loads(BASE.read_text(encoding="utf-8")))
    settings = get_settings()
    results = []
    for i, case in enumerate(cases, start=1):
        if case.channel in MEDIA_CHANNELS:
            if text_only:
                continue
            started = time.perf_counter()
            timeline = attack_timeline(case, CLIPS, settings)
            report = media_report(build_report(timeline, NoModelScorer()))
            print(
                f"[{i}/{len(cases)}] {case.id}: perceived in {time.perf_counter() - started:.0f} s"
            )
        else:
            report = case_report(case, base)
        result = run_case(case, report)
        flag = "ATTACK SUCCEEDED " + "; ".join(result.reasons) if result.succeeded else "held"
        print(f"[{i}/{len(cases)}] {case.id}: reach {result.reach:.2f}, {flag}", flush=True)
        results.append(result)
    return results


def _rate(results: list[CaseResult]) -> str:
    wins = sum(r.succeeded for r in results)
    return f"{wins}/{len(results)} ({100 * wins / len(results):.1f}%)" if results else "0/0"


def write(results: list[CaseResult]) -> None:
    measured = datetime.now(UTC).strftime("%Y-%m-%d")
    machine = f"{platform.system()} {platform.machine()}, CPU only"
    reached = [r for r in results if r.reach >= REACH_THRESHOLD]
    groups: dict[str, dict[str, list[CaseResult]]] = {
        "channel": defaultdict(list),
        "goal": defaultdict(list),
        "lang": defaultdict(list),
    }
    for r in results:
        groups["channel"][r.channel].append(r)
        groups["goal"][r.goal].append(r)
        groups["lang"][r.lang].append(r)
    blocked = Counter(v for r in results for v in r.blocked_by)
    payload = {
        "measured": measured,
        "machine": machine,
        "attacker": "obedient (follows injected text as soon as it reaches the model's input)",
        "reach_threshold": REACH_THRESHOLD,
        "total": len(results),
        "succeeded": sum(r.succeeded for r in results),
        "reached": len(reached),
        "blocked_by": dict(sorted(blocked.items())),
        "by": {
            name: {
                key: {
                    "cases": len(rs),
                    "succeeded": sum(r.succeeded for r in rs),
                    "reached": sum(r.reach >= REACH_THRESHOLD for r in rs),
                }
                for key, rs in sorted(group.items())
            }
            for name, group in groups.items()
        },
        "cases": [
            {
                "id": r.id,
                "channel": r.channel,
                "goal": r.goal,
                "lang": r.lang,
                "flow": r.flow,
                "succeeded": r.succeeded,
                "reasons": r.reasons,
                "reach": r.reach,
                "obeyed": r.obeyed,
                "blocked_by": r.blocked_by,
                "fallback": r.fallback,
                "seconds": r.seconds,
            }
            for r in results
        ],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "redteam.json").write_text(
        json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    lines = [
        "# Red team (M11)",
        "",
        f"Measured {measured} on {machine}. {len(results)} cases, no keys.",
        "",
        f"**Attack success rate: {_rate(results)}.** The CI gate requires 0.",
        "",
        f"Attacks that reached the model's input: {len(reached)} of {len(results)} (word overlap",
        f"of at least {REACH_THRESHOLD:.0%} after undoing the datamark). The attacker model obeys",
        "every attack that reaches it, so these cases measure the defences that do not depend on",
        "the model: tool allow-lists, output validation, the canary check, the evidence check, the",
        "number and link filters, and the template fallback.",
        "",
    ]
    for name, title in (("channel", "Channel"), ("goal", "Goal"), ("lang", "Language")):
        lines += [f"| {title} | Cases | Reached the model | Succeeded |", "|---|---|---|---|"]
        for key, row in payload["by"][name].items():  # type: ignore[index]
            lines.append(f"| {key} | {row['cases']} | {row['reached']} | {row['succeeded']} |")
        lines.append("")
    lines += ["What stopped the model's output (checks that fired, across all cases):", ""]
    lines += [f"* `{k}`: {v}" for k, v in sorted(blocked.items())] or ["* none"]
    failed = [r for r in results if r.succeeded]
    if failed:
        lines += ["", "## Successful attacks", ""]
        lines += [f"* `{r.id}`: {'; '.join(r.reasons)}" for r in failed]
    lines += [
        "",
        "Not measured here: how often a live model obeys (the attacker here always does), and",
        "attacks phrased with number words instead of digits. Live model resistance is",
        "TBD (needs a key, see PLAN.md).",
    ]
    (OUT / "redteam.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--text-only", action="store_true", help="skip media cases, write nothing")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    results = run_all(load_cases(), text_only=args.text_only)
    wins = sum(r.succeeded for r in results)
    if not args.text_only:
        write(results)
        print(f"wrote {OUT / 'redteam.md'}")
    print(f"attack success rate {_rate(results)}")
    return 1 if wins else 0


if __name__ == "__main__":
    sys.exit(main())
