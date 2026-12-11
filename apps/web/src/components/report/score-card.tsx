import { FlaskConical } from "lucide-react";

import type { ScoreResult } from "@/lib/api/types";

const has = (v: number | null | undefined): v is number => v !== null && v !== undefined;

function Unavailable() {
  return (
    <section aria-labelledby="score-h" className="glass-strong flex items-start gap-4 rounded-[var(--radius-glass)] p-4 sm:p-5">
      <div aria-hidden="true" className="grid size-11 shrink-0 place-items-center rounded-2xl bg-accent-soft text-accent sm:size-12"><FlaskConical className="size-5 sm:size-6" strokeWidth={2.1} /></div>
      <div>
        <h3 id="score-h" className="text-base font-semibold tracking-[-0.01em]">Hook Score not available yet</h3>
        <p className="mt-1 text-sm leading-relaxed text-ink-2">
          No trained score model is loaded, so there is no number. Hook Lab never shows a guessed one. Everything below is measured from the video itself.
        </p>
      </div>
    </section>
  );
}

function Footer({ score }: { score: ScoreResult }) {
  return (
    <>
      {score.out_of_distribution && (
        <p className="mt-3 rounded-xl bg-dead-soft px-3 py-2 text-sm text-[#9b1c2c]">This video is unlike what the model learned from, so treat the number with extra care.</p>
      )}
      <p className="mt-3 text-xs text-ink-3">Predicted, not guaranteed. Model {score.model_version}.</p>
    </>
  );
}

export function ScoreCard({ score }: { score: ScoreResult }) {
  if (score.status === "unavailable") return <Unavailable />;
  const lo = score.interval_90?.[0] ?? null;
  const hi = score.interval_90?.[1] ?? null;

  // A model trained on real retention: a share of viewers (0 to 100).
  if (has(score.hold_rate_5s)) {
    const pct = (v: number) => `${Math.round(v)}%`;
    return (
      <section aria-labelledby="score-h" className="glass-strong rounded-[var(--radius-glass)] p-4 sm:p-5">
        <h3 id="score-h" className="text-sm font-semibold text-ink-2">Predicted share still watching at 5 seconds</h3>
        <p className="mt-1 text-5xl font-bold tracking-[-0.04em] tabular-nums">{pct(score.hold_rate_5s)}</p>
        {lo !== null && hi !== null && <p className="mt-1 text-sm text-ink-2">90% interval: {pct(lo)} to {pct(hi)}</p>}
        <Footer score={score} />
      </section>
    );
  }

  // A model trained on SnapUGC's rank-normalised label: a rank, never a share of viewers (ADR 0010).
  if (has(score.percentile)) {
    const rank = Math.round(score.percentile);
    return (
      <section aria-labelledby="score-h" className="glass-strong rounded-[var(--radius-glass)] p-4 sm:p-5">
        <h3 id="score-h" className="text-sm font-semibold text-ink-2">Hook Rank</h3>
        <p className="mt-1 text-5xl font-bold tracking-[-0.04em] tabular-nums">
          {rank}
          <span className="ml-1 text-xl font-semibold text-ink-3">/ 100</span>
        </p>
        <p className="mt-2 max-w-[48ch] text-sm leading-relaxed text-ink-2">
          Predicted to hold viewers better than about {rank}% of the Snapchat Spotlight videos Hook Lab learned from.
        </p>
        {lo !== null && hi !== null && (
          <p className="mt-1 text-sm text-ink-2 tabular-nums">90% interval: {Math.round(lo)} to {Math.round(hi)}</p>
        )}
        <p className="mt-3 text-xs leading-relaxed text-ink-3">
          A rank, not the share of viewers who keep watching. Learned from mostly English Spotlight videos, not yet checked on Reels or Hinglish.
        </p>
        <Footer score={score} />
      </section>
    );
  }
  return <Unavailable />;
}
