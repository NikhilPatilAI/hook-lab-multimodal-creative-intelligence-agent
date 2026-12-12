"use client";

import { Download, Loader2, Lock } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import type { Poll, PollResults } from "@/lib/api/types";
import { arenaApi, beatText, verdict } from "@/lib/arena";
import { cn } from "@/lib/cn";

export function ArenaView({ initial }: { initial: Poll[] }) {
  const [polls, setPolls] = useState<Poll[]>(initial);
  const [open, setOpen] = useState<string | null>(null);
  const [results, setResults] = useState<Record<string, PollResults>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function show(id: string) {
    if (open === id) return setOpen(null);
    setOpen(id);
    setBusy(id);
    setError(null);
    try {
      const r = await arenaApi.results(id);
      setResults((prev) => ({ ...prev, [id]: r }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load results.");
    } finally {
      setBusy(null);
    }
  }

  async function close(id: string) {
    setBusy(id);
    try {
      await arenaApi.close(id);
      setPolls((ps) => ps.map((p) => (p.id === id ? { ...p, closed_at: new Date().toISOString() } : p)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not close the poll.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="mt-8 grid gap-3">
      {polls.length === 0 && <p className="text-sm text-ink-3">No polls yet.</p>}
      {polls.map((p) => (
        <section key={p.id} className="glass-strong rounded-[var(--radius-glass)] p-4 sm:p-5">
          <button type="button" onClick={() => void show(p.id)} aria-expanded={open === p.id} className="flex w-full flex-wrap items-baseline justify-between gap-2 text-left">
            <span className="text-[16px] font-semibold text-ink">{p.title}</span>
            <span className="text-[13px] tabular-nums text-ink-3">
              {p.votes} votes from {p.voters} {p.voters === 1 ? "person" : "people"}
              {p.closed_at ? " · closed" : ""}
            </span>
          </button>
          {open === p.id && busy === p.id && !results[p.id] && <Loader2 className="mt-3 size-4 motion-safe:animate-spin" aria-hidden="true" />}
          {open === p.id && results[p.id] !== undefined && <Results r={results[p.id] as PollResults} />}
          {open === p.id && !p.closed_at && (
            <Button className="mt-3" size="sm" variant="ghost" disabled={busy !== null} onClick={() => void close(p.id)}>
              <Lock className="size-4" aria-hidden="true" /> Close voting
            </Button>
          )}
        </section>
      ))}
      {error && <p className="text-sm text-dead" role="alert">{error}</p>}
      {polls.some((p) => p.kind === "script") && (
        <a href="/api/hl/v1/arena/preferences.jsonl" download className="inline-flex items-center gap-2 text-sm font-semibold text-accent hover:text-accent-deep">
          <Download className="size-4" aria-hidden="true" /> Download text preferences (JSONL, for training)
        </a>
      )}
    </div>
  );
}

function Results({ r }: { r: PollResults }) {
  const items = r.poll.items;
  return (
    <div className="mt-3">
      <ul className="grid gap-2">
        {r.beat_original.map((b) => {
          const item = items[b.item];
          if (!item) return null;
          return (
            <li key={b.item} className="rounded-2xl border border-white/60 bg-white/40 p-3">
              <span className="flex flex-wrap items-baseline justify-between gap-2">
                <span className="text-[15px] font-medium text-ink">{item.text ?? item.label}</span>
                <span className={cn("rounded-full px-2.5 py-0.5 text-xs font-semibold", item.proven ? "bg-live-soft text-live" : "bg-white/70 text-ink-2")}>
                  {item.proven ? "Model: proven" : "Model: not proven"}
                </span>
              </span>
              <span className="mt-1 block text-[13px] tabular-nums text-ink-2">{beatText(b, r.min_voters)}</span>
              {b.ci_low != null && b.ci_high != null && (
                <span className="mt-0.5 block text-xs text-ink-3">{verdict(b.ci_low, b.ci_high)}</span>
              )}
            </li>
          );
        })}
      </ul>
      <p className="mt-3 text-[13px] leading-relaxed text-ink-3">
        Chances come from a Bradley-Terry model over all votes, with intervals from resampling voters.
        {r.alpha != null
          ? ` Voters agree with each other at Krippendorff's alpha ${r.alpha.toFixed(2)} over ${r.alpha_units} pairs.`
          : " Agreement between voters shows once two people vote on the same pair."}{" "}
        About {r.votes_needed_60_40} votes on a pair tell a 60/40 preference from a coin flip. {r.skips > 0 && `${r.skips} skipped.`}
      </p>
    </div>
  );
}
