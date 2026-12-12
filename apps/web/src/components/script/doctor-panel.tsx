"use client";

import { Loader2, Stethoscope } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { CostNote } from "@/components/billing/cost-note";
import { AskPeople } from "@/components/arena/ask-people";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/field";
import type { BlindTest, RankedRewrite, ScriptRun, Voice } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import {
  VERDICT_TEXT,
  displayLine,
  gainLabel,
  rewriteVerdict,
  scoreLabel,
  scriptApi,
  type Script,
} from "@/lib/script";

const FEATURE_LABELS: Record<string, string> = {
  question_early: "Question early",
  addresses_viewer: "Talks to the viewer",
  number_early: "Number early",
  warning: "Warning or mistake",
  greeting_start: "Opens with a greeting",
};

const BADGE = {
  beats: "bg-live-soft text-live",
  "not-proven": "bg-white/70 text-ink-2",
  unscored: "bg-white/70 text-ink-3",
} as const;

/** Script Doctor: paste a script, get the hook scored from text alone and five rewrites ranked by
 * the same trained model. The panel shows the measured weakness of a text-only score next to it. */
export function DoctorPanel({ voices }: { voices: Voice[] }) {
  const [script, setScript] = useState("");
  const [voiceId, setVoiceId] = useState<string>("");
  const [run, setRun] = useState<ScriptRun | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [view, setView] = useState<Script>("roman");

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!script.trim()) return;
    setBusy(true);
    setError(null);
    try {
      setRun(await scriptApi.doctor(script, voiceId || null));
      setView("roman");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Try again.");
    } finally {
      setBusy(false);
    }
  }

  const result = run?.result ?? null;
  const hasDevanagari = Boolean(result?.rewrites.some((r) => r.devanagari));

  return (
    <div className="mt-8 grid gap-5">
      <form onSubmit={submit} className="glass grid gap-4 rounded-[var(--radius-glass)] p-4 sm:p-5">
        <div className="grid gap-2">
          <Label htmlFor="script">Your script or hook</Label>
          <textarea
            id="script"
            value={script}
            onChange={(e) => setScript(e.target.value)}
            maxLength={5000}
            rows={5}
            placeholder="Kya aap bhi ye galti karte ho? Aaj main batata hoon…"
            className="w-full rounded-2xl border border-white/80 bg-white/70 px-4 py-3 text-[15px] leading-relaxed text-ink shadow-[inset_0_1px_2px_rgb(14_15_44/0.06)] placeholder:text-ink-3 focus:border-accent focus:bg-white focus:outline-none focus:ring-4 focus:ring-accent/15"
          />
          <p className="text-xs text-ink-3">English, Roman Hinglish or Devanagari. Only the opening that fits the first 5 seconds is scored.</p>
        </div>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="grid min-w-[12rem] gap-2">
            <Label htmlFor="voice">Write in my voice</Label>
            <select
              id="voice"
              value={voiceId}
              onChange={(e) => setVoiceId(e.target.value)}
              className="h-11 rounded-2xl border border-white/80 bg-white/70 px-3 text-[15px] text-ink focus:border-accent focus:outline-none focus:ring-4 focus:ring-accent/15"
            >
              <option value="">No voice</option>
              {voices.map((v) => (
                <option key={v.id} value={v.id}>{v.name}</option>
              ))}
            </select>
          </div>
          <div className="flex items-center gap-3">
            <Link href="/voice" className="text-sm font-semibold text-accent hover:text-accent-deep">Manage voices</Link>
            <Button type="submit" disabled={busy || !script.trim()}>
              {busy ? <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" /> : <Stethoscope className="size-4" aria-hidden="true" />}
              Doctor my hook
            </Button>
          </div>
        </div>
        <CostNote kind="script" />
        {error && <p className="text-sm text-dead" role="alert">{error}</p>}
      </form>

      <div aria-live="polite">
        {busy && (
          <p className="flex items-center gap-2 text-sm text-ink-2">
            <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" /> Writing rewrites and scoring each one…
          </p>
        )}
        {run && result && !busy && (
          <section aria-labelledby="sd-h" className="glass rounded-[var(--radius-glass)] p-4 sm:p-5" data-testid="doctor-result">
            <h2 id="sd-h" className="text-base font-semibold tracking-[-0.01em]">Your hook</h2>
            <p className="mt-2 text-[17px] leading-snug text-ink">{result.hook}</p>
            <p className="mt-2 text-sm tabular-nums text-ink-2">
              Text score: {scoreLabel(result.original)}
            </p>
            {result.original.reason && <p className="mt-1 text-sm text-ink-2">{result.original.reason}</p>}
            {result.original.language_warning && (
              <p className="mt-2 rounded-2xl bg-dead-soft px-3 py-2 text-[13px] leading-snug text-dead">{result.original.language_warning}</p>
            )}
            {result.original_features.length > 0 && (
              <ul className="mt-3 flex flex-wrap gap-1.5" aria-label="What the hook does">
                {result.original_features.map((f) => (
                  <li key={f} className="rounded-full bg-white/70 px-2.5 py-0.5 text-xs font-medium text-ink-2">{FEATURE_LABELS[f] ?? f}</li>
                ))}
              </ul>
            )}

            <p className="mt-4 text-[13px] leading-relaxed text-ink-3">
              {result.source_note}{" "}
              {result.srocc !== null && result.srocc !== undefined && result.margin !== null && result.margin !== undefined
                ? `Scores come from text alone, which ranks hooks weakly (rank correlation ${result.srocc.toFixed(2)} on held-out hooks). A rewrite beats your hook only when every model in the ensemble gives it more than ${result.margin.toFixed(1)} points, the most a punctuation-only change moved the score. Predicted, not guaranteed.`
                : "Predicted, not guaranteed."}
            </p>

            <div className="mt-5 flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-base font-semibold tracking-[-0.01em]">
                Rewrites{result.voice ? ` in the voice of ${result.voice}` : ""}
              </h3>
              {hasDevanagari && (
                <div role="group" aria-label="Script" className="flex rounded-full bg-white/60 p-0.5 text-xs font-semibold">
                  {(["roman", "devanagari"] as const).map((s) => (
                    <button
                      key={s}
                      type="button"
                      aria-pressed={view === s}
                      onClick={() => setView(s)}
                      className={cn("rounded-full px-3 py-1", view === s ? "bg-ink text-white" : "text-ink-2")}
                    >
                      {s === "roman" ? "Roman" : "देवनागरी"}
                    </button>
                  ))}
                </div>
              )}
            </div>
            <ol className="mt-3 grid gap-2">
              {result.rewrites.map((r) => (
                <RewriteRow key={r.text} r={r} view={view} />
              ))}
            </ol>

            {result.voice && run.id && <BlindTestBox runId={run.id} />}
            {run.id && result.rewrites.length > 0 && <AskPeople kind="script" runId={run.id} />}
          </section>
        )}
      </div>
    </div>
  );
}

function RewriteRow({ r, view }: { r: RankedRewrite; view: Script }) {
  const kind = rewriteVerdict(r);
  return (
    <li className="rounded-2xl border border-white/60 bg-white/40 p-3">
      <span className="flex flex-wrap items-baseline justify-between gap-2">
        <span className="text-[15px] font-medium leading-snug text-ink">{displayLine(r, view)}</span>
        <span className={cn("rounded-full px-2.5 py-0.5 text-xs font-semibold", BADGE[kind])}>{VERDICT_TEXT[kind]}</span>
      </span>
      <span className="mt-1 block text-[13px] tabular-nums text-ink-2">{gainLabel(r)}</span>
      {r.score.language_warning && <span className="mt-1 block text-xs text-dead">Hinglish or Hindi: the score is unmeasured for this language.</span>}
      {(r.reasons ?? []).length > 0 && (
        <ul className="mt-1.5 grid gap-0.5">
          {(r.reasons ?? []).map((reason) => (
            <li key={reason.feature} className="text-xs leading-relaxed text-ink-3">{reason.text}</li>
          ))}
        </ul>
      )}
    </li>
  );
}

function BlindTestBox({ runId }: { runId: string }) {
  const [test, setTest] = useState<BlindTest | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function act(task: () => Promise<BlindTest>) {
    setBusy(true);
    setError(null);
    try {
      setTest(await task());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-5 rounded-2xl border border-white/60 bg-white/40 p-3 sm:p-4" data-testid="blind-test">
      <h3 className="text-[15px] font-semibold">Which one sounds like you?</h3>
      <p className="mt-1 text-[13px] leading-snug text-ink-3">
        One line is written in your voice and one without it, in random order. Your pick is recorded so we can check whether the voice works.
      </p>
      {!test && (
        <Button className="mt-3" size="sm" variant="glass" disabled={busy} onClick={() => void act(() => scriptApi.blindTest(runId))}>
          {busy && <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" />} Start the blind test
        </Button>
      )}
      {test && (
        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          {test.options.map((option, i) => {
            const picked = test.choice === i;
            const voiced = test.voiced_index === i;
            return (
              <button
                key={i}
                type="button"
                disabled={busy || test.choice !== null}
                onClick={() => void act(() => scriptApi.answer(test.id, i as 0 | 1))}
                aria-pressed={picked}
                className={cn(
                  "rounded-2xl border p-3 text-left text-[15px] leading-snug transition-colors disabled:cursor-default",
                  picked ? "border-accent/40 bg-accent-soft/60" : "border-white/60 bg-white/50 hover:bg-white/75",
                )}
              >
                <span className="block text-xs font-semibold text-ink-3">{i === 0 ? "A" : "B"}</span>
                {option}
                {test.choice !== null && (
                  <span className="mt-1 block text-xs font-semibold text-ink-2">{voiced ? "Written in your voice" : "Written without your voice"}</span>
                )}
              </button>
            );
          })}
        </div>
      )}
      {test?.picked_voiced !== null && test?.picked_voiced !== undefined && (
        <p className="mt-2 text-sm text-ink-2" role="status">
          {test.picked_voiced ? "You picked the line written in your voice." : "You picked the line written without your voice."}
        </p>
      )}
      {error && <p className="mt-2 text-sm text-dead" role="alert">{error}</p>}
    </div>
  );
}
