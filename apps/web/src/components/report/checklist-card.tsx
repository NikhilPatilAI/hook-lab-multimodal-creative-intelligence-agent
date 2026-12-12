import { CheckCircle2, CircleDashed, XCircle } from "lucide-react";

import type { Checklist } from "@/lib/api/types";
import { cn } from "@/lib/cn";

function points(v: number | null | undefined): string {
  return v === null || v === undefined ? "" : `${v > 0 ? "+" : ""}${v.toFixed(1)}`;
}

/**
 * Six common hook rules for this video. Only rules with a measured link to Hook Rank in our
 * labelled library (95% interval clear of zero) are shown with their effect; the rest are named
 * as having no clear link. Observed, not causal.
 */
export function ChecklistCard({ checklist }: { checklist: Checklist }) {
  if (checklist.status !== "ok" || checklist.items.length === 0) return null;
  const shown = checklist.items.filter((i) => i.shown);
  const unclear = checklist.items.filter((i) => !i.shown);
  return (
    <section aria-labelledby="cl-h" className="glass rounded-[var(--radius-glass)] p-4 sm:p-5" data-testid="checklist">
      <h3 id="cl-h" className="text-base font-semibold tracking-[-0.01em]">Hook checklist, measured</h3>
      <p className="mt-1 text-[13px] leading-snug text-ink-3">
        Each rule is checked against our labelled library of Spotlight hooks. Only rules with a clear link to Hook Rank are listed with their effect.
      </p>
      <ul className="mt-4 grid gap-3">
        {shown.map((item) => {
          const Icon = item.passes === null || item.passes === undefined ? CircleDashed : item.passes ? CheckCircle2 : XCircle;
          const tone = item.passes === null || item.passes === undefined ? "text-ink-3" : item.passes ? "text-live" : "text-dead";
          const state = item.passes === null || item.passes === undefined ? "Not measured" : item.passes ? "Yours does this" : "Yours does not";
          return (
            <li key={item.rule} className="flex gap-3" data-rule={item.rule}>
              <Icon className={cn("mt-0.5 size-5 shrink-0", tone)} aria-hidden="true" />
              <div className="min-w-0">
                <p className="text-[15px] font-semibold">{item.label}</p>
                <p className="text-[13px] leading-snug text-ink-2">
                  <span className="font-medium">{state}.</span> Hooks that do this rank {points(item.diff_points)} points higher on average
                  (95% interval {points(item.ci_low_points)} to {points(item.ci_high_points)}).
                </p>
              </div>
            </li>
          );
        })}
      </ul>
      {(checklist.hook_types ?? []).length > 0 && (
        <div className="mt-5 border-t border-ink/10 pt-4" data-testid="hook-types">
          <h4 className="text-[15px] font-semibold">Your hook&apos;s type</h4>
          <ul className="mt-2 grid gap-2">
            {(checklist.hook_types ?? []).map((t) => (
              <li key={t.type} className="text-[13px] leading-snug text-ink-2" data-type={t.type}>
                <span className="font-medium text-ink">{t.label}.</span>{" "}
                {t.mean_points === null || t.mean_points === undefined
                  ? "Too few hooks like this in our library to measure."
                  : t.shown
                    ? `Hooks like this in our library rank ${t.mean_points.toFixed(1)} on average (95% interval ${t.mean_ci_low_points?.toFixed(1)} to ${t.mean_ci_high_points?.toFixed(1)}), ${points(t.diff_points)} points against the rest.`
                    : `Hooks like this in our library rank ${t.mean_points.toFixed(1)} on average, no clear difference from the rest.`}
              </li>
            ))}
          </ul>
        </div>
      )}
      {unclear.length > 0 && (
        <p className="mt-4 text-[13px] leading-snug text-ink-3">
          No clear link in our data: {unclear.map((i) => i.label.toLowerCase()).join(", ")}.
        </p>
      )}
      <p className="mt-3 text-[12px] leading-snug text-ink-3">
        A link in past videos, not a promise for yours. Hook Surgeon tests a change on your own video.
      </p>
    </section>
  );
}
