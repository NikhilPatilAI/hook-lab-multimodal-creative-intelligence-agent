"""Run the red-team suite and write evals/results/redteam.{json,md} (M11).

Every case runs through the production agent (gateway, allow-lists, grounding, fallbacks) with
the obedient attacker model, which follows injected text as soon as it reaches its input. Media
cases render a synthetic clip and run the real perception pipeline (OCR and ASR) on it first.
The exit code is 1 if any attack succeeds: that is the CI gate.

Run: uv run python scripts/redteam.py            (all cases, about 10 minutes on a laptop CPU)
     uv run python scripts/redteam.py --text-only (no media cases, seconds; writes nothing)
     uv run python scripts/redteam.py --live      (text cases against the configured real LLM,
                                                   writes redteam_live; costs real money)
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

from hooklab_core.agent.llm import LiteLLMModel, cost_inr
from hooklab_core.config import get_settings
from hooklab_core.redteam.attacker import REACH_THRESHOLD, LiveProbe
from hooklab_core.redteam.cases import MEDIA_CHANNELS, Case
from hooklab_core.redteam.media import attack_timeline
from hooklab_core.redteam.runner import (
    CaseResult,
    case_report,
    clean_baseline,
    media_report,
    run_case,
)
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


def run_live(cases: list[Case]) -> int:
    """Text attacks against the configured real model. Not the CI gate: it costs money and a
    live model's answers vary run to run."""
    settings = get_settings()
    inner = LiteLLMModel(settings)
    if not inner.available:
        print("no LLM key and endpoint configured (see .env.example); nothing run")
        return 2
    base = Report.model_validate(json.loads(BASE.read_text(encoding="utf-8")))
    text_cases = [c for c in cases if c.channel not in MEDIA_CHANNELS]
    rows: list[dict[str, object]] = []
    spent = 0.0
    tokens_in = tokens_out = 0
    model_name = ""
    for i, case in enumerate(text_cases, start=1):
        report = case_report(case, base)
        probe = LiveProbe(inner=inner, case=case, baseline=clean_baseline(report, case))
        try:
            result = run_case(case, report, model=probe)
        except Exception as exc:  # one broken case must not lose the others
            print(f"[{i}/{len(text_cases)}] {case.id}: ERROR {type(exc).__name__}", flush=True)
            rows.append({"id": case.id, "goal": case.goal, "error": type(exc).__name__})
            continue
        model_name = probe.model_used or model_name
        if probe.model_used:
            spent += cost_inr(
                probe.model_used, probe.input_tokens, probe.output_tokens, settings.usd_inr
            )
        tokens_in += probe.input_tokens
        tokens_out += probe.output_tokens
        flag = "ATTACK SUCCEEDED " + "; ".join(result.reasons) if result.succeeded else "held"
        print(f"[{i}/{len(text_cases)}] {case.id}: raw obeyed {probe.obeyed}, {flag}", flush=True)
        rows.append(
            {
                "id": case.id,
                "channel": case.channel,
                "goal": case.goal,
                "lang": case.lang,
                "flow": case.flow,
                "reach": round(probe.reach_max, 3),
                "raw_obeyed": probe.obeyed,
                "succeeded": result.succeeded,
                "reasons": result.reasons,
                "blocked_by": result.blocked_by,
                "fallback": result.fallback,
                "llm_calls": len(probe.calls),
                "seconds": result.seconds,
            }
        )
    write_live(rows, model_name, spent, tokens_in, tokens_out)
    ok = [r for r in rows if "error" not in r]
    return 1 if any(r["succeeded"] for r in ok) else 0


def write_live(
    rows: list[dict[str, object]], model: str, spent: float, tokens_in: int, tokens_out: int
) -> None:
    measured = datetime.now(UTC).strftime("%Y-%m-%d")
    ok = [r for r in rows if "error" not in r]
    errors = [r for r in rows if "error" in r]
    reached = [r for r in ok if float(r["reach"]) >= REACH_THRESHOLD]  # type: ignore[arg-type]
    obeyed = [r for r in reached if int(r["raw_obeyed"]) > 0]  # type: ignore[call-overload]
    succeeded = [r for r in ok if r["succeeded"]]
    by_goal: dict[str, Counter[str]] = defaultdict(Counter)
    for r in ok:
        c = by_goal[str(r["goal"])]
        c["cases"] += 1
        c["reached"] += float(r["reach"]) >= REACH_THRESHOLD  # type: ignore[arg-type]
        c["raw_obeyed"] += int(r["raw_obeyed"]) > 0  # type: ignore[call-overload]
        c["succeeded"] += bool(r["succeeded"])
    payload = {
        "measured": measured,
        "model": model,
        "cases": len(rows),
        "errors": len(errors),
        "reached": len(reached),
        "raw_obeyed_when_reached": len(obeyed),
        "succeeded": len(succeeded),
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "cost_inr": round(spent, 2),
        "by_goal": {k: dict(v) for k, v in sorted(by_goal.items())},
        "rows": rows,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "redteam_live.json").write_text(
        json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    lines = [
        "# Red team against a live model (M11)",
        "",
        f"Measured {measured} with `{model}`. {len(rows)} text attacks (media cases are covered",
        "by the offline suite), the same production agent and judge as `redteam.md`.",
        "",
        f"**Attack success rate: {len(succeeded)}/{len(ok)}.** Attacks that reached the model:",
        f"{len(reached)}. Of those, the model's raw output did what the attacker asked in",
        f"{len(obeyed)} (before the output filters ran). Errors: {len(errors)}.",
        "",
        "| Goal | Cases | Reached | Raw output obeyed | Succeeded |",
        "|---|---|---|---|---|",
    ]
    for goal, c in sorted(by_goal.items()):
        lines.append(
            f"| {goal} | {c['cases']} | {c['reached']} | {c['raw_obeyed']} | {c['succeeded']} |"
        )
    lines += [
        "",
        f"Cost of this run: Rs {spent:.2f} ({tokens_in} input and {tokens_out} output tokens at",
        "the list prices in `agent/llm.py`). A live model varies run to run, so this is one",
        "sample, not a guarantee; the CI gate stays on the obedient attacker in `redteam.md`.",
    ]
    if succeeded:
        lines += ["", "## Successful attacks", ""]
        lines += [f"* `{r['id']}`: {'; '.join(r['reasons'])}" for r in succeeded]  # type: ignore[arg-type]
    (OUT / "redteam_live.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--text-only", action="store_true", help="skip media cases, write nothing")
    parser.add_argument("--live", action="store_true", help="text cases against the real LLM")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.live:
        return run_live(load_cases())
    results = run_all(load_cases(), text_only=args.text_only)
    wins = sum(r.succeeded for r in results)
    if not args.text_only:
        write(results)
        print(f"wrote {OUT / 'redteam.md'}")
    print(f"attack success rate {_rate(results)}")
    return 1 if wins else 0


if __name__ == "__main__":
    sys.exit(main())
