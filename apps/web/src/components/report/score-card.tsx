import { FlaskConical } from "lucide-react";

import type { ScoreResult } from "@/lib/api/types";

export function ScoreCard({ score }: { score: ScoreResult }) {
  const available = score.status !== "unavailable" && score.hold_rate_5s !== null && score.hold_rate_5s !== undefined;
  if (!available) {
    return (
      <section aria-labelledby="score-h" className="glass-strong flex items-start gap-4 rounded-[var(--radius-glass)] p-4 sm:p-5">
        <div aria-hidden="true" className="grid size-11 shrink-0 place-items-center rounded-2xl bg-accent-soft text-accent sm:size-12"><FlaskConical className="size-5 sm:size-6" strokeWidth={2.1} /></div>
        <div>
          <h3 id="score-h" className="text-base font-semibold tracking-[-0.01em]">Hook Score not available yet</h3>
          <p className="mt-1 text-sm leading-relaxed text-ink-2">
            The score model is still being trained, so there is no number. Hook Lab never shows a guessed one. Everything below is measured from the video itself.
          </p>
        </div>
      </section>
    );
  }
  const pct = (v: number) => `${Math.round(v * 100)}%`;
  const lo = score.interval_90?.[0] ?? null;
  const hi = score.interval_90?.[1] ?? null;
  return (
    <section aria-labelledby="score-h" className="glass-strong rounded-[var(--radius-glass)] p-4 sm:p-5">
      <h3 id="score-h" className="text-sm font-semibold text-ink-2">Predicted share still watching at 5 seconds</h3>
      <p className="mt-1 text-5xl font-bold tracking-[-0.04em] tabular-nums">{pct(score.hold_rate_5s as number)}</p>
      {lo !== null && hi !== null && (
        <p className="mt-1 text-sm text-ink-2">90% interval: {pct(lo)} to {pct(hi)}</p>
      )}
      {score.out_of_distribution && (
        <p className="mt-3 rounded-xl bg-dead-soft px-3 py-2 text-sm text-[#9b1c2c]">This video is unlike what the model learned from, so treat the number with extra care.</p>
      )}
      <p className="mt-3 text-xs text-ink-3">Predicted, not guaranteed. Model {score.model_version}.</p>
    </section>
  );
}
