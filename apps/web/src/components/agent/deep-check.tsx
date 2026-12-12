"use client";

import { Loader2, Sparkles } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";

import { CostNote } from "@/components/billing/cost-note";
import { Button } from "@/components/ui/button";
import { agentApi, cites, latest, rupees } from "@/lib/agent";
import type { AgentRun, Evidence } from "@/lib/api/types";

import { EvidenceChips } from "./evidence-chips";
import { TracePanel } from "./trace-panel";

type Props = { reportId: string; evidence: Evidence[]; onSeek: (t: number) => void };

/** The analysis agent: a cited diagnosis, and a card when it needs the creator's answer. */
export function DeepCheck({ reportId, evidence, onSeek }: Props) {
  const [run, setRun] = useState<AgentRun | null>(null);
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState<string | null>(null);

  // A paused run survives reloads and API restarts: pick it up from the server.
  useEffect(() => {
    let live = true;
    agentApi
      .runs(reportId)
      .then((threads) => {
        const last = latest(threads, "analyze");
        return last ? agentApi.run(last.id) : null;
      })
      .then((found) => { if (live && found) setRun(found); })
      .catch(() => undefined)
      .finally(() => { if (live) setLoaded(true); });
    return () => { live = false; };
  }, [reportId]);

  async function act(task: () => Promise<AgentRun>) {
    setBusy(true);
    setError(null);
    try {
      setRun(await task());
      setAnswer("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Try again.");
    } finally {
      setBusy(false);
    }
  }

  function sendAnswer(event: FormEvent) {
    event.preventDefault();
    if (run) void act(() => agentApi.resume(run.thread_id, { answer: answer.trim() }));
  }

  const pause = run?.status === "interrupted" ? run.interrupt : null;
  const result = run?.status === "done" ? run.analysis : null;

  return (
    <section aria-labelledby="dc-h" className="glass rounded-[var(--radius-glass)] p-4 sm:p-5" data-testid="deep-check">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 id="dc-h" className="text-base font-semibold tracking-[-0.01em]">Diagnosis</h3>
          <p className="mt-1 text-[13px] leading-snug text-ink-3">
            The agent reads the evidence, cites it, and asks you when the model is unsure.
          </p>
          <CostNote kind="agent" className="mt-1" />
        </div>
        {loaded && !pause && (
          <Button size="sm" variant={result ? "glass" : "primary"} disabled={busy} onClick={() => void act(() => agentApi.analyse(reportId))}>
            {busy ? <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" /> : <Sparkles className="size-4" aria-hidden="true" />}
            {result ? "Run again" : "Diagnose"}
          </Button>
        )}
      </div>

      <div aria-live="polite">
        {pause?.type === "question" && (
          <form onSubmit={sendAnswer} className="mt-4 rounded-2xl border border-accent/25 bg-accent-soft/70 p-4" data-testid="interrupt-card">
            <label htmlFor="dc-answer" className="block text-[15px] font-semibold leading-snug text-ink">{pause.question}</label>
            <textarea
              id="dc-answer"
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              rows={2}
              maxLength={1000}
              placeholder="For example: a cooking reel for college students, posted on Instagram"
              className="mt-3 w-full resize-y rounded-2xl border border-white/80 bg-white/85 px-4 py-2.5 text-[15px] text-ink placeholder:text-ink-3 focus:border-accent focus:outline-none focus:ring-4 focus:ring-accent/15"
            />
            <div className="mt-3 flex flex-wrap gap-2">
              <Button type="submit" size="sm" disabled={busy || !answer.trim()}>
                {busy && <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" />}
                Send answer
              </Button>
              <Button type="button" size="sm" variant="ghost" disabled={busy} onClick={() => run && void act(() => agentApi.resume(run.thread_id, { answer: "" }))}>
                Skip
              </Button>
            </div>
          </form>
        )}

        {pause?.type === "approval" && (
          <div className="mt-4 rounded-2xl border border-accent/25 bg-accent-soft/70 p-4" data-testid="interrupt-card">
            <p className="text-[15px] font-semibold leading-snug text-ink">{pause.message}</p>
            {pause.est_cost_inr !== null && pause.est_cost_inr !== undefined && (
              <p className="mt-1 text-[13px] text-ink-2">Estimated cost {rupees(pause.est_cost_inr)}</p>
            )}
            <div className="mt-3 flex flex-wrap gap-2">
              <Button size="sm" disabled={busy} onClick={() => run && void act(() => agentApi.resume(run.thread_id, { approved: true }))}>Approve</Button>
              <Button size="sm" variant="glass" disabled={busy} onClick={() => run && void act(() => agentApi.resume(run.thread_id, { approved: false }))}>Decline</Button>
            </div>
          </div>
        )}

        {result && (
          <div className="mt-4" data-testid="diagnosis">
            <p className="text-[15px] leading-relaxed text-ink">{result.diagnosis.summary}</p>
            <ul className="mt-2 divide-y divide-ink/[0.07]">
              {result.diagnosis.claims.map((claim) => (
                <li key={claim.text} className="py-3">
                  <p className="text-[14px] leading-snug text-ink-2">{claim.text}</p>
                  <EvidenceChips items={cites(claim.evidence_ids, evidence)} onSeek={onSeek} />
                </li>
              ))}
            </ul>
            {result.diagnosis.first_fix && (
              <p className="mt-3 text-[15px] leading-snug text-ink">
                <span className="font-semibold">First fix: </span>
                {result.diagnosis.first_fix}
              </p>
            )}
            {result.context && <p className="mt-2 text-[13px] text-ink-3">Your context: {result.context}</p>}
            {result.diagnosis_source === "template" && (
              <p className="mt-3 text-xs font-medium text-ink-3">
                Written by code from the measured evidence. No language model is connected yet.
              </p>
            )}
          </div>
        )}
      </div>

      {error && <p role="alert" className="mt-3 text-[13px] font-medium text-dead">{error}</p>}
      {run && <TracePanel trace={run.trace} label="How this diagnosis was made" />}
    </section>
  );
}
