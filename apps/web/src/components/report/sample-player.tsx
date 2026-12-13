"use client";

import { Pause, Play } from "lucide-react";

import type { Timeline } from "@/lib/api/types";

import { SafeArea } from "./safe-area";

/**
 * Stand-in player for the landing sample: the synthetic test video itself is not shipped, so
 * this draws what the analysis measured (the on-screen text and the spoken words) at their times.
 */
export function SamplePlayer({ timeline, current, playing, onToggle }: { timeline: Timeline; current: number; playing: boolean; onToggle: () => void }) {
  const text = timeline.ocr.find((l) => l.t <= current + 0.01 && current - l.t < 1.6) ?? null;
  const words = timeline.transcript?.words ?? [];
  const spoken = words.filter((w) => w.start <= current && current - w.start < 1.6).slice(-6).map((w) => w.text.trim()).join(" ");
  return (
    <div className="relative aspect-[9/16] w-full overflow-hidden rounded-[1.25rem] bg-[#0b0c1d] shadow-[0_30px_60px_-30px_rgb(14_15_44/0.8)]">
      <div className="absolute inset-0" role="img" aria-label={`Drawn preview of ${timeline.video.filename}`}>
      <div className="absolute inset-x-0 top-0 h-1 bg-white/15"><div className="h-full bg-white" style={{ width: `${Math.min(current / timeline.hook_horizon_s, 1) * 100}%` }} /></div>
      <span className="absolute left-3 top-3 rounded-full bg-black/50 px-2.5 py-1 text-xs font-semibold tabular-nums text-white">{current.toFixed(1)}s</span>
      <span className="absolute right-3 top-3 rounded-full bg-white/15 px-2.5 py-1 text-[12px] font-medium text-white/90">Drawn from the analysis</span>
      {spoken && <p className="absolute inset-x-[10%] top-[44%] text-center text-[15px] font-medium text-white">{spoken}</p>}
      <SafeArea />
      {text && (
        <p className="absolute text-center font-bold text-white" style={{ left: `${text.bbox.x0 * 100}%`, width: `${(text.bbox.x1 - text.bbox.x0) * 100}%`, top: `${text.bbox.y0 * 100}%`, fontSize: "clamp(12px, 4.4vw, 18px)" }}>
          {text.text}
        </p>
      )}
      </div>
      <button type="button" onClick={onToggle} className="absolute bottom-3 left-3 grid size-10 place-items-center rounded-full bg-white/90 text-ink shadow-lg transition-transform hover:scale-105" aria-label={playing ? "Pause preview" : "Play preview"}>
        {playing ? <Pause className="size-4" fill="currentColor" /> : <Play className="size-4" fill="currentColor" />}
      </button>
    </div>
  );
}
