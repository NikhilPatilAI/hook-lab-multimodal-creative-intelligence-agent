import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { buttonVariants } from "@/components/ui/button";
import { headline, momentTime, shareText } from "@/lib/share";
import { fetchPublic } from "@/lib/share-server";

type Params = { params: Promise<{ token: string }> };

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { token } = await params;
  const report = await fetchPublic(token);
  const title = shareText(report ? headline(report) : null);
  return {
    title,
    description: "A first-5-seconds check from Hook Lab. Predicted, not guaranteed.",
    // Share links are capabilities: keep them out of search indexes.
    robots: { index: false, follow: false },
    openGraph: { title, type: "website" },
    twitter: { card: "summary_large_image", title },
  };
}

/** The public view of a shared report: score, interval and key moments. No video or words. */
export default async function SharePage({ params }: Params) {
  const { token } = await params;
  const report = await fetchPublic(token);
  if (!report) notFound();
  const h = headline(report);
  return (
    <div className="mx-auto mt-12 max-w-xl px-4 sm:mt-16">
      <p className="text-sm font-medium text-ink-3">Shared from Hook Lab · {report.duration_s.toFixed(1)}s video</p>
      <section aria-labelledby="pub-score" className="glass-strong mt-3 rounded-[var(--radius-glass)] p-5 sm:p-6">
        {h ? (
          <>
            <h1 id="pub-score" className="text-sm font-semibold text-ink-2">{h.title}</h1>
            <p className="mt-1 text-6xl font-bold tracking-[-0.04em] tabular-nums">
              {h.big}
              {h.unit && <span className="ml-1 text-2xl font-semibold text-ink-3">{h.unit}</span>}
            </p>
            {h.interval && <p className="mt-1 text-sm text-ink-2 tabular-nums">{h.interval}</p>}
            {report.value_kind === "percentile" && (
              <p className="mt-2 text-[13px] leading-relaxed text-ink-3">
                A rank among the Snapchat Spotlight videos Hook Lab learned from, not the share of viewers who keep watching.
              </p>
            )}
          </>
        ) : (
          <>
            <h1 id="pub-score" className="text-xl font-semibold">First 5 seconds, checked</h1>
            <p className="mt-1 text-sm text-ink-2">No trained score model was loaded for this check, so there is no number. Hook Lab never shows a guessed one.</p>
          </>
        )}
        {report.out_of_distribution && (
          <p className="mt-3 rounded-xl bg-dead-soft px-3 py-2 text-sm text-[#9b1c2c]">This video is unlike what the model learned from, so treat the number with extra care.</p>
        )}
        <p className="mt-3 text-xs text-ink-3">Predicted, not guaranteed.{report.model_version ? ` Model ${report.model_version}.` : ""}</p>
      </section>

      {report.moments.length > 0 && (
        <section aria-labelledby="pub-moments" className="glass mt-5 rounded-[var(--radius-glass)] p-5">
          <h2 id="pub-moments" className="text-base font-semibold">Key moments</h2>
          <ul className="mt-3 grid gap-2.5">
            {report.moments.map((m) => (
              <li key={`${m.label}-${m.t ?? "x"}`} className="flex gap-3 text-[15px]">
                <span className="w-14 shrink-0 tabular-nums text-ink-3">{momentTime(m.t)}</span>
                <span>
                  <span className="font-semibold">{m.label}</span>
                  {m.detail && <span className="block text-[13px] text-ink-2">{m.detail}</span>}
                </span>
              </li>
            ))}
          </ul>
          {report.dead_windows > 0 && <p className="mt-3 text-[13px] text-ink-3">{report.dead_windows} moments in the first 5 seconds looked dead.</p>}
        </section>
      )}

      <div className="mt-6 flex flex-wrap gap-2">
        <Link className={buttonVariants()} href="/signup">Check your own hook</Link>
        <a className={buttonVariants({ variant: "glass" })} href={`/s/${token}/story`} target="_blank" rel="noreferrer">Stories card</a>
      </div>
    </div>
  );
}
