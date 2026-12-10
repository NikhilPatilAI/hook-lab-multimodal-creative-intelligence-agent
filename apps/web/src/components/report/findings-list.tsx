"use client";

import { AlertTriangle, CheckCircle2, Info, Play } from "lucide-react";

import type { Finding } from "@/lib/evidence";
import { formatSeconds } from "@/lib/evidence";
import { cn } from "@/lib/cn";

const ICON = { warn: AlertTriangle, ok: CheckCircle2, info: Info } as const;

function chip(t: number) {
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-white/80 px-2.5 py-1 text-xs font-semibold tabular-nums text-ink">
      <Play className="size-3" fill="currentColor" aria-hidden="true" />
      {formatSeconds(t)}
    </span>
  );
}

export function FindingsList({ items, onSeek }: { items: Finding[]; onSeek: (t: number) => void }) {
  return (
    <ul className="-mx-2 divide-y divide-ink/[0.07]" aria-label="Findings">
      {items.map((f) => {
        const Icon = ICON[f.flag];
        const body = (
          <>
            <span
              className={cn(
                "grid size-9 shrink-0 place-items-center rounded-xl",
                f.flag === "warn" && "bg-dead-soft text-dead",
                f.flag === "ok" && "bg-live-soft text-live",
                f.flag === "info" && "bg-accent-soft text-accent",
              )}
              aria-hidden="true"
            >
              <Icon className="size-[18px]" strokeWidth={2.2} />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block text-[15px] font-semibold tracking-[-0.01em] text-ink">{f.title}</span>
              <span className="mt-0.5 block text-[13px] leading-snug text-ink-2">{f.detail}</span>
              {f.t !== null && <span className="mt-1.5 sm:hidden">{chip(f.t)}</span>}
            </span>
            {f.t !== null && <span className="hidden shrink-0 sm:block">{chip(f.t)}</span>}
          </>
        );
        const base = "flex w-full items-start gap-3 rounded-2xl px-2 py-3 text-left sm:items-center";
        return (
          <li key={f.ids.join(",")}>
            {f.t !== null ? (
              <button
                type="button"
                onClick={() => onSeek(f.t as number)}
                aria-label={`${f.title}. Play from ${formatSeconds(f.t)}`}
                data-evidence={f.ids.join(" ")}
                className={cn(base, "cursor-pointer transition-colors duration-200 hover:bg-white/70")}
              >
                {body}
              </button>
            ) : (
              <div className={base} data-evidence={f.ids.join(" ")}>{body}</div>
            )}
          </li>
        );
      })}
    </ul>
  );
}
