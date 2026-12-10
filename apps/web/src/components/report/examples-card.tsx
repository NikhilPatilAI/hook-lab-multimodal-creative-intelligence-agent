import { Library } from "lucide-react";

import type { Report } from "@/lib/api/types";
import { matchLabel, percentileBand } from "@/lib/examples";

type Examples = NonNullable<Report["examples"]>;

/** Library videos that held viewers and resemble this one. Their text comes from other people's
 * videos: it is rendered as plain text, never as markup or links. */
export function ExamplesCard({ examples }: { examples: Examples }) {
  if (examples.status !== "ok" || !examples.items?.length) {
    return (
      <section aria-labelledby="ex-h" className="glass flex items-start gap-4 rounded-[var(--radius-glass)] p-4 sm:p-5">
        <div aria-hidden="true" className="grid size-10 shrink-0 place-items-center rounded-2xl bg-accent-soft text-accent"><Library className="size-5" strokeWidth={2.1} /></div>
        <div>
          <h3 id="ex-h" className="text-base font-semibold tracking-[-0.01em]">Videos that held viewers</h3>
          <p className="mt-1 text-sm leading-relaxed text-ink-2">{examples.reason || "No similar examples for this report."}</p>
        </div>
      </section>
    );
  }
  return (
    <section aria-labelledby="ex-h" className="glass rounded-[var(--radius-glass)] p-4 sm:p-5" data-testid="examples">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 id="ex-h" className="text-base font-semibold tracking-[-0.01em]">Videos that held viewers</h3>
        <p className="text-[13px] text-ink-3">What they do early, not proven causes</p>
      </div>
      <ol className="mt-4 grid gap-3">
        {examples.items.map((item) => (
          <li key={item.id} className="rounded-2xl border border-white/60 bg-white/40 p-4">
            <p className="text-[15px] font-medium leading-snug text-ink">&ldquo;{item.hook_text}&rdquo;</p>
            <p className="mt-1.5 text-xs text-ink-3">{percentileBand(item.label_percentile)} · {matchLabel(item.match)}</p>
            {item.why.length > 0 && (
              <ul className="mt-2.5 grid gap-1 text-[13px] leading-relaxed text-ink-2">
                {item.why.map((line) => <li key={line} className="flex gap-2"><span aria-hidden="true" className="mt-2 size-1 shrink-0 rounded-full bg-accent" />{line}</li>)}
              </ul>
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}
