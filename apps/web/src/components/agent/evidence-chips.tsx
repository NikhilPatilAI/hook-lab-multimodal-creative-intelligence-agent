"use client";

import { Play } from "lucide-react";

import type { Cite } from "@/lib/agent";

/** Cited evidence as chips. A chip with a time plays the video from there. */
export function EvidenceChips({ items, onSeek }: { items: Cite[]; onSeek: (t: number) => void }) {
  if (items.length === 0) return null;
  return (
    <ul className="mt-2.5 flex flex-wrap gap-1.5" aria-label="Evidence cited">
      {items.map((c) => (
        <li key={c.id}>
          {c.t !== null ? (
            <button
              type="button"
              onClick={() => onSeek(c.t as number)}
              data-evidence={c.id}
              className="inline-flex cursor-pointer items-center gap-1 rounded-full bg-accent-soft px-2.5 py-1 text-xs font-semibold tabular-nums text-accent-deep transition-colors duration-200 hover:bg-accent hover:text-white"
            >
              <Play className="size-3" fill="currentColor" aria-hidden="true" />
              <span className="sr-only">Play from </span>
              {c.label}
            </button>
          ) : (
            <span data-evidence={c.id} className="inline-flex items-center rounded-full bg-white/80 px-2.5 py-1 text-xs font-semibold text-ink-2">
              {c.label}
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}
