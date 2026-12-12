"""Does Creator Voice make Script Doctor's rewrites sound more like the creator? (M10)

For each synthetic persona in ``evals/creator_voice/personas.json`` the eval builds the voice
from its past lines (with the production ``build_profile`` and ``nearest_lines``), runs the
production ``ScriptDoctor`` on each draft hook with and without the voice, and measures every
rewrite against the persona's profile with ``style_distance``:

* signature phrase rate: the share of rewrites that use one of the persona's signature phrases;
* Hindi mix gap: how far the rewrite's share of Hindi words is from the persona's;
* length gap: how far the rewrite's word count is from the persona's mean line length.

Both the top-ranked rewrite (what the creator sees first, and what the blind test uses) and all
five are reported, with the paired difference (voice minus no voice) and a bootstrap 95% CI over
hooks. Ranking uses the served model's text scorer when it is installed.

Modes:
* ``template`` (default, free): template rewrites. The voice changes them mechanically (the
  top signature phrase and the persona's Hindi mix), so this checks the plumbing, not writing.
* ``--live``: the configured LLM writes the rewrites (costs money; ``--max-inr`` caps it through
  the same budget ledger the app uses). This is the real test of the prompt.

Neither is the final proof: creators picking their own voice in blind tests is (stored in
``voice_tests`` and tallied per voice). Style distance is a proxy; read the example rows.

Run: uv run python ml/eval/creator_voice.py [--live --max-inr 40]
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from hooklab_core.agent.llm import Budgets, LiteLLMModel, LlmService, MemoryLedger, NullModel
from hooklab_core.config import Settings
from hooklab_core.retrieval.embed import LazyEmbedder
from hooklab_core.scoring import load_scorer
from hooklab_core.script.doctor import MAX_EXAMPLES, DoctorResult, ScriptDoctor, VoiceContext
from hooklab_core.script.features import hook_from_script
from hooklab_core.script.service import build_script_service
from hooklab_core.script.voice import (
    VoiceDoc,
    VoiceProfile,
    build_profile,
    nearest_lines,
    style_distance,
)

ROOT = Path(__file__).resolve().parents[2]
PERSONAS = ROOT / "evals" / "creator_voice" / "personas.json"
OUT = ROOT / "evals" / "results"
SEED = 20261212
RESAMPLES = 2000
WS = uuid.UUID("c0ffee00-0000-4000-8000-00000000000a")


def _doctor(settings: Settings, *, live: bool, max_inr: float) -> tuple[ScriptDoctor, Any]:
    model: Any = LiteLLMModel(settings) if live else NullModel()
    if live and not model.available:
        raise SystemExit("no LLM key and endpoint configured (see .env.example); nothing run")
    ledger = MemoryLedger()
    llm = LlmService(
        model,
        ledger,
        budgets=Budgets(run_inr=max_inr, workspace_month_inr=max_inr),
        usd_inr=settings.usd_inr,
        cache=None,
    )
    service = build_script_service(
        engine=None, scorer=load_scorer(settings), embedder=LazyEmbedder(settings), llm=llm
    )
    return service.doctor, ledger


def _measure(texts: list[str], profile: VoiceProfile) -> dict[str, float]:
    ds = [style_distance(t, profile) for t in texts]
    return {
        "signature": float(np.mean([d.signature_hit for d in ds])),
        "hindi_gap": float(np.mean([d.hindi_share_gap for d in ds])),
        "words_gap": float(np.mean([d.words_gap for d in ds])),
    }


def _paired(diffs: list[float], rng: np.random.Generator) -> dict[str, float]:
    arr = np.asarray(diffs, dtype=np.float64)
    boots = arr[rng.integers(0, len(arr), size=(RESAMPLES, len(arr)))].mean(axis=1)
    return {
        "mean": float(arr.mean()),
        "ci_low": float(np.quantile(boots, 0.025)),
        "ci_high": float(np.quantile(boots, 0.975)),
    }


def run(*, live: bool, max_inr: float) -> dict[str, Any]:
    settings = Settings()
    doctor, ledger = _doctor(settings, live=live, max_inr=max_inr)
    personas = json.loads(PERSONAS.read_text(encoding="utf-8"))["personas"]
    rows: list[dict[str, Any]] = []
    for p in personas:
        profile = build_profile([VoiceDoc(name="past_lines.txt", text="\n".join(p["lines"]))])
        for draft in p["hooks"]:
            hook = hook_from_script(draft, doctor.hook_words)
            examples = nearest_lines(hook, profile.lines, None, None, k=MAX_EXAMPLES)
            voice = VoiceContext(name=p["name"], profile=profile, examples=examples)
            out: dict[str, DoctorResult] = {}
            for label, v in (("plain", None), ("voice", voice)):
                out[label] = doctor.run(
                    workspace_id=WS, run_id=f"cv-{uuid.uuid4()}", script=draft, voice=v
                )
            row: dict[str, Any] = {"persona": p["name"], "hook": hook}
            for label, result in out.items():
                texts = [r.text for r in result.rewrites]
                row[label] = {
                    "source": result.source,
                    "top": texts[0] if texts else None,
                    "texts": texts,
                    "top_style": _measure(texts[:1], profile) if texts else None,
                    "all_style": _measure(texts, profile) if texts else None,
                }
            rows.append(row)
            print(f"{p['name']}: {hook[:50]!r} done", flush=True)

    rng = np.random.default_rng(SEED)
    usable = [r for r in rows if r["plain"]["top"] and r["voice"]["top"]]
    summary: dict[str, Any] = {}
    for scope in ("top_style", "all_style"):
        summary[scope] = {}
        for metric in ("signature", "hindi_gap", "words_gap"):
            plain = [r["plain"][scope][metric] for r in usable]
            voiced = [r["voice"][scope][metric] for r in usable]
            summary[scope][metric] = {
                "plain": float(np.mean(plain)),
                "voice": float(np.mean(voiced)),
                "diff": _paired([v - q for v, q in zip(voiced, plain, strict=True)], rng),
            }
    sources = sorted({r[c]["source"] for r in rows for c in ("plain", "voice")})
    spent = sum(c.cost_inr for c in getattr(ledger, "calls", []))
    return {
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "mode": "live" if live else "template",
        "sources": sources,
        "model": (settings.llm_strong_models[0] if settings.llm_strong_models else None)
        if live
        else None,
        "scorer_ranked": doctor.scorer.available,
        "personas": len(personas),
        "hooks": len(rows),
        "usable": len(usable),
        "cost_inr": round(spent, 2),
        "summary": summary,
        "rows": rows,
    }


def _fmt(d: dict[str, float], pct: bool) -> str:
    k = 100.0 if pct else 1.0
    unit = " pts" if pct else ""
    return f"{k * d['mean']:+.1f}{unit} [{k * d['ci_low']:+.1f}, {k * d['ci_high']:+.1f}]"


def write(result: dict[str, Any]) -> None:
    stem = "creator_voice_live" if result["mode"] == "live" else "creator_voice"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{stem}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    s = result["summary"]
    day = result["measured_at"][:10]
    mode = (
        f"live rewrites from `{result['model']}` (cost Rs {result['cost_inr']:.2f})"
        if result["mode"] == "live"
        else "template rewrites (no language model: this checks the plumbing, not writing)"
    )
    lines = [
        "# Creator Voice: rewrites with and without the voice (M10)",
        "",
        f"Measured {day} on {result['personas']} synthetic personas and {result['hooks']} draft "
        f"hooks ({result['usable']} usable), {mode}. Ranked by the served text scorer: "
        f"{'yes' if result['scorer_ranked'] else 'no (not installed)'}. Rewrite sources seen: "
        f"{', '.join(result['sources'])}.",
        "",
        "Difference is voice minus no voice, paired by hook, with a bootstrap 95% CI. Signature "
        "rate should go up; the two gaps should go down.",
        "",
        "| Rewrites | Measure | No voice | With voice | Difference [95% CI] |",
        "|---|---|---|---|---|",
    ]
    names = {
        "signature": "Uses a signature phrase",
        "hindi_gap": "Hindi mix gap",
        "words_gap": "Length gap (words)",
    }
    for scope, label in (("top_style", "Top ranked"), ("all_style", "All five")):
        for metric, name in names.items():
            m = s[scope][metric]
            pct = metric != "words_gap"
            k = 100.0 if pct else 1.0
            lines.append(
                f"| {label} | {name} | {k * m['plain']:.1f}{'%' if pct else ''} | "
                f"{k * m['voice']:.1f}{'%' if pct else ''} | {_fmt(m['diff'], pct)} |"
            )
    lines += [
        "",
        "Style distance is a proxy for sounding like the creator. The real test is the blind "
        "test in the app: the creator picks between the best rewrite with and without their "
        "voice, unlabelled; picks are tallied per voice.",
        "",
        "## Examples (top-ranked rewrite)",
        "",
        "| Persona | Hook | No voice | With voice |",
        "|---|---|---|---|",
    ]
    seen: set[str] = set()
    for r in result["rows"]:
        if r["persona"] in seen:
            continue
        seen.add(r["persona"])
        lines.append(
            f"| {r['persona']} | {r['hook']} | {r['plain']['top']} | {r['voice']['top']} |"
        )
    (OUT / f"{stem}.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--live", action="store_true", help="rewrites from the configured LLM")
    parser.add_argument("--max-inr", type=float, default=40.0, help="spend cap for --live")
    args = parser.parse_args()
    result = run(live=args.live, max_inr=args.max_inr)
    write(result)
    print(
        (OUT / ("creator_voice_live.md" if args.live else "creator_voice.md")).read_text(
            encoding="utf-8"
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
