"use client";

import { Mic, ScanFace, Type } from "lucide-react";

import type { Window } from "@/lib/api/types";
import { cn } from "@/lib/cn";

type Props = { windows: Window[]; horizon: number; current: number; onSeek: (t: number) => void };

function describe(w: Window): string {
  if (w.dead === true) return "dead moment: no speech, text, face or motion";
  const parts = [w.has_speech && "speech", w.has_text && "on-screen text", w.has_face && "a face", w.cut_count > 0 && "a cut"].filter(Boolean);
  if (w.dead === false) return parts.length ? `something happening: ${parts.join(", ")}` : "something happening: motion";
  return "not measured";
}

export function Timeline({ windows, horizon, current, onSeek }: Props) {
  const head = Math.min(Math.max(current / horizon, 0), 1);
  const showHead = current <= horizon + 0.05;
  return (
    <div>
      <div className="relative">
        <div className="grid gap-1 sm:gap-1.5" style={{ gridTemplateColumns: `repeat(${windows.length}, minmax(0, 1fr))` }}>
          {windows.map((w) => {
            const active = current >= w.start && current < w.end;
            return (
              <button
                key={w.index}
                type="button"
                onClick={() => onSeek(w.start)}
                aria-label={`${w.start.toFixed(1)} to ${w.end.toFixed(1)} seconds, ${describe(w)}`}
                className={cn(
                  "group relative flex h-14 flex-col items-center justify-end gap-1 rounded-lg border pb-2 sm:h-16 sm:rounded-xl transition-[transform,box-shadow] duration-200 hover:-translate-y-0.5",
                  w.dead === true && "border-dead/25 bg-dead-soft/90",
                  w.dead === false && "border-live/20 bg-live-soft/90",
                  w.dead === null && "border-white/70 bg-white/50",
                  active && "ring-2 ring-ink ring-offset-2 ring-offset-white/60",
                )}
              >
                <span className="flex flex-col items-center gap-0.5 text-ink-2 sm:flex-row" aria-hidden="true">
                  {w.has_speech && <Mic className="size-3" strokeWidth={2.4} />}
                  {w.has_text && <Type className="size-3" strokeWidth={2.4} />}
                  {w.has_face && <ScanFace className="size-3" strokeWidth={2.4} />}
                </span>
                <span
                  aria-hidden="true"
                  className={cn(
                    "h-1 w-[70%] rounded-full",
                    w.dead === true && "bg-[repeating-linear-gradient(135deg,var(--color-dead)_0_4px,transparent_4px_7px)]",
                    w.dead === false && "bg-live",
                    w.dead === null && "bg-unknown",
                  )}
                />
              </button>
            );
          })}
        </div>
        {showHead && (
          <span
            aria-hidden="true"
            className="pointer-events-none absolute -top-1.5 -bottom-1.5 w-0.5 rounded-full bg-ink shadow-[0_0_0_3px_rgb(255_255_255/0.7)]"
            style={{ left: `calc(${head * 100}% - 1px)` }}
          />
        )}
      </div>
      <div className="mt-1.5 grid gap-1 sm:gap-1.5 text-[12px] tabular-nums text-ink-3" style={{ gridTemplateColumns: `repeat(${windows.length}, minmax(0, 1fr))` }}>
        {windows.map((w) => <span key={w.index} className={cn("text-center", w.index % 2 === 1 && "max-sm:invisible")}>{w.start.toFixed(1)}s</span>)}
      </div>
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1.5 text-[13px] text-ink-2">
        <span className="inline-flex items-center gap-1.5"><i className="block h-2.5 w-4 rounded-sm bg-[repeating-linear-gradient(135deg,var(--color-dead)_0_3px,transparent_3px_5px)]" />Dead moment</span>
        <span className="inline-flex items-center gap-1.5"><i className="block h-2.5 w-4 rounded-sm bg-live" />Something happening</span>
        <span className="inline-flex items-center gap-1.5"><Mic className="size-3.5" />Speech</span>
        <span className="inline-flex items-center gap-1.5"><Type className="size-3.5" />Text</span>
        <span className="inline-flex items-center gap-1.5"><ScanFace className="size-3.5" />Face</span>
      </div>
    </div>
  );
}
