"use client";

import { ArrowUp, Loader2 } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { CostNote } from "@/components/billing/cost-note";
import { Button } from "@/components/ui/button";
import { SUGGESTIONS, agentApi, cites, latest, turnTraces } from "@/lib/agent";
import type { AgentRun, Evidence } from "@/lib/api/types";

import { EvidenceChips } from "./evidence-chips";
import { TracePanel } from "./trace-panel";

type Props = { reportId: string; evidence: Evidence[]; onSeek: (t: number) => void };

/** Ask Hook Lab: questions about this report, answered from its evidence. */
export function AskPanel({ reportId, evidence, onSeek }: Props) {
  const [run, setRun] = useState<AgentRun | null>(null);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // Pick up the latest chat on this report, so a reload keeps the conversation.
  useEffect(() => {
    let live = true;
    agentApi
      .runs(reportId)
      .then((threads) => {
        const last = latest(threads, "chat");
        return last ? agentApi.run(last.id) : null;
      })
      .then((found) => { if (live && found) setRun(found); })
      .catch(() => undefined);
    return () => { live = false; };
  }, [reportId]);

  async function ask(question: string) {
    const q = question.trim();
    if (!q || pending) return;
    setPending(q);
    setError(null);
    setDraft("");
    try {
      setRun(await agentApi.chat(reportId, q, run?.thread_id ?? null));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Try again.");
      setDraft(q);
    } finally {
      setPending(null);
      inputRef.current?.focus();
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    void ask(draft);
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      void ask(draft);
    }
  }

  const turns = run?.turns ?? [];
  const traces = run ? turnTraces(run.trace) : [];

  return (
    <section aria-labelledby="ask-h" className="glass rounded-[var(--radius-glass)] p-4 sm:p-5" data-testid="ask-panel">
      <h3 id="ask-h" className="text-base font-semibold tracking-[-0.01em]">Ask Hook Lab</h3>
      <p className="mt-1 text-[13px] leading-snug text-ink-3">
        Answers cite the evidence above. They explain the score; they never make one up.
      </p>

      <div className="mt-4 grid gap-4" aria-live="polite">
        {turns.map((turn, i) => (
          <div key={`${i}-${turn.question}`} className="grid gap-2" data-testid="chat-turn">
            <p className="ml-auto max-w-[85%] rounded-2xl rounded-br-md bg-ink px-3.5 py-2.5 text-[15px] leading-snug text-white">
              {turn.question}
            </p>
            <div className="max-w-[95%] rounded-2xl rounded-bl-md bg-white/80 px-3.5 py-3">
              <p className="text-[15px] leading-relaxed text-ink">{turn.answer}</p>
              <EvidenceChips items={cites(turn.evidence_ids, evidence)} onSeek={onSeek} />
              {turn.source === "template" && (
                <p className="mt-2.5 text-xs font-medium text-ink-3">
                  Written by code from the measured evidence. No language model is connected yet.
                </p>
              )}
              <TracePanel trace={traces[i] ?? []} />
            </div>
          </div>
        ))}
        {pending && (
          <div className="grid gap-2">
            <p className="ml-auto max-w-[85%] rounded-2xl rounded-br-md bg-ink/85 px-3.5 py-2.5 text-[15px] leading-snug text-white">{pending}</p>
            <p className="inline-flex items-center gap-2 text-[13px] font-medium text-ink-2">
              <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" />
              Reading the evidence…
            </p>
          </div>
        )}
      </div>

      {turns.length === 0 && !pending && (
        <ul className="mt-1 flex flex-wrap gap-2" aria-label="Suggested questions">
          {SUGGESTIONS.map((s) => (
            <li key={s}>
              <button
                type="button"
                onClick={() => void ask(s)}
                className="cursor-pointer rounded-full border border-ink/10 bg-white/60 px-3 py-1.5 text-[13px] font-medium text-ink-2 transition-colors duration-200 hover:border-accent/40 hover:bg-white hover:text-ink"
              >
                {s}
              </button>
            </li>
          ))}
        </ul>
      )}

      {error && <p role="alert" className="mt-3 text-[13px] font-medium text-dead">{error}</p>}

      <form onSubmit={onSubmit} className="mt-4 flex items-end gap-2">
        <label htmlFor="ask-input" className="sr-only">Your question</label>
        <textarea
          id="ask-input"
          ref={inputRef}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={onKeyDown}
          rows={1}
          maxLength={1000}
          placeholder="Ask about your first 5 seconds"
          className="field-sizing-content max-h-40 min-h-11 w-full resize-none rounded-2xl border border-white/80 bg-white/70 px-4 py-2.5 text-[15px] text-ink shadow-[inset_0_1px_2px_rgb(14_15_44/0.06)] placeholder:text-ink-3 transition-colors focus:border-accent focus:bg-white focus:outline-none focus:ring-4 focus:ring-accent/15"
        />
        <Button type="submit" size="md" className="size-11 shrink-0 px-0" disabled={!draft.trim() || pending !== null} aria-label="Send question">
          <ArrowUp className="size-5" aria-hidden="true" />
        </Button>
      </form>
      <CostNote kind="chat" className="mt-2" />
    </section>
  );
}
