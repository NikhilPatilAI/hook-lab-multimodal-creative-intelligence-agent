"use client";

import { ChevronRight } from "lucide-react";

import type { TraceEvent } from "@/lib/api/types";
import { rupees, steps, traceCost } from "@/lib/agent";
import { cn } from "@/lib/cn";

/** "How this was made": every tool call and model call behind an answer, in plain words. */
export function TracePanel({ trace, label = "How this answer was made" }: { trace: TraceEvent[]; label?: string }) {
  const items = steps(trace);
  if (items.length === 0) return null;
  const cost = traceCost(trace);
  return (
    <details className="group mt-3 rounded-2xl border border-ink/[0.07] bg-white/45 open:bg-white/70" data-testid="trace-panel">
      <summary className="flex cursor-pointer list-none items-center gap-2 rounded-2xl px-3 py-2 text-[13px] font-semibold text-ink-2 transition-colors hover:text-ink [&::-webkit-details-marker]:hidden">
        <ChevronRight className="size-3.5 shrink-0 transition-transform duration-200 group-open:rotate-90" aria-hidden="true" />
        <span className="flex-1">{label}</span>
        <span className="font-medium tabular-nums text-ink-3">
          {items.length} {items.length === 1 ? "step" : "steps"} · {rupees(cost)}
        </span>
      </summary>
      <ol className="grid gap-2 px-3 pb-3 pt-1">
        {items.map((s) => (
          <li key={s.key} className="flex gap-2.5 text-[13px] leading-snug">
            <span
              aria-hidden="true"
              className={cn(
                "mt-1.5 size-1.5 shrink-0 rounded-full",
                s.tone === "ok" && "bg-live",
                s.tone === "warn" && "bg-dead",
                s.tone === "muted" && "bg-unknown",
              )}
            />
            <span className="min-w-0">
              <span className="font-semibold text-ink">{s.title}</span>
              {s.detail && <span className="text-ink-2"> · {s.detail}</span>}
            </span>
          </li>
        ))}
      </ol>
    </details>
  );
}
