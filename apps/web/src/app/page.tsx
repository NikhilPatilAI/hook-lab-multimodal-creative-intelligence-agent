import Link from "next/link";
import { ArrowRight, Upload } from "lucide-react";

import { ReportView } from "@/components/report/report-view";
import { buttonVariants } from "@/components/ui/button";
import { UploadPanel } from "@/components/upload/upload-panel";
import sample from "@/content/sample-report.json";
import type { Report } from "@/lib/api/types";
import { getToken } from "@/lib/session";

const SAMPLE = sample as unknown as Report;

const STEPS = [
  { title: "Upload", body: "Drop the final edit straight from your phone. Hook Lab checks the file, then reads every frame, word and caption of the opening." },
  { title: "See where it goes quiet", body: "The first 5 seconds are split into ten half-second moments. Dead moments, a late first word and text outside the safe area are flagged with their timestamps." },
  { title: "Fix it and check again", body: "Re-upload the new cut and compare. Suggested edits will be re-tested by the model before Hook Lab ever shows them to you." },
];

export default async function Home() {
  const signedIn = Boolean(await getToken());
  return (
    <div className="mx-auto max-w-6xl px-4 sm:px-5">
      <section aria-labelledby="hero-h" className="pt-14 text-center sm:pt-20">
        <h1 id="hero-h" className="mx-auto max-w-[17ch] text-[clamp(2.1rem,7.4vw,3.9rem)] font-bold leading-[1.06] tracking-[-0.04em]">
          Know if your hook holds <span className="text-accent">before you post.</span>
        </h1>
        <p className="mx-auto mt-5 max-w-[44ch] text-[clamp(1.05rem,2.3vw,1.25rem)] leading-relaxed text-ink-2">
          Upload a video and see, half second by half second, where the first 5 seconds go quiet. Every finding comes with its timestamp.
        </p>
        <div className="mx-auto mt-9 max-w-2xl text-left">
          {signedIn ? (
            <UploadPanel />
          ) : (
            <Link
              href="/signup?next=/upload"
              className="glass-strong group flex flex-col items-center gap-4 rounded-[2rem] border-2 border-dashed border-white/80 px-6 py-10 text-center transition-[transform,border-color] duration-300 ease-[var(--ease-out-expo)] hover:-translate-y-0.5 hover:border-accent/50 sm:flex-row sm:py-6 sm:text-left"
            >
              <span className="grid size-14 shrink-0 place-items-center rounded-2xl bg-accent-soft text-accent">
                <Upload className="size-6" strokeWidth={2.2} aria-hidden="true" />
              </span>
              <span className="flex-1">
                <span className="block text-lg font-semibold tracking-[-0.015em]">Drop your Reel or Short</span>
                <span className="block text-sm text-ink-2">MP4, MOV or WEBM, up to 3 minutes</span>
              </span>
              <span className={buttonVariants({ size: "lg", className: "w-full sm:w-auto" })}>
                Analyze my video <ArrowRight className="size-4" aria-hidden="true" />
              </span>
            </Link>
          )}
          <p className="mt-3 text-center text-[13px] font-medium text-ink-2">Your video stays private to your workspace.</p>
        </div>
      </section>

      <section id="sample" aria-labelledby="sample-h" className="mt-20 scroll-mt-28">
        <div>
          <div className="flex flex-wrap items-center justify-between gap-3 pb-5">
            <div className="flex flex-wrap items-center gap-2.5">
              <h2 id="sample-h" className="text-2xl font-bold tracking-[-0.03em]">{SAMPLE.timeline.video.filename}</h2>
              <span className="rounded-full bg-[#fff2d6] px-2.5 py-1 text-xs font-semibold text-[#7a4b00]">Sample · synthetic test video, real analysis</span>
            </div>
            <span className="rounded-full bg-live-soft px-2.5 py-1 text-xs font-semibold text-[#0a6a3c]">Analysis done</span>
          </div>
          <ReportView report={SAMPLE} />
        </div>
      </section>

      <section id="how" aria-labelledby="how-h" className="mt-28 scroll-mt-28">
        <h2 id="how-h" className="max-w-[22ch] text-[clamp(1.75rem,4.2vw,2.6rem)] font-bold leading-[1.08] tracking-[-0.04em]">
          From upload to a clear fix in about a minute.
        </h2>
        <ol className="glass mt-8 divide-y divide-white/70 rounded-[2rem] px-6 sm:px-8">
          {STEPS.map((s, i) => (
            <li key={s.title} className="grid gap-2 py-6 sm:grid-cols-[260px_1fr] sm:gap-8">
              <h3 className="flex items-center gap-3 text-lg font-semibold tracking-[-0.015em]">
                <span className="grid size-8 place-items-center rounded-full bg-ink text-sm font-semibold text-white tabular-nums" aria-hidden="true">{i + 1}</span>
                {s.title}
              </h3>
              <p className="max-w-[62ch] text-[15px] leading-relaxed text-ink-2">{s.body}</p>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="honest-h" className="glass-ink mt-10 flex flex-col gap-6 rounded-[2rem] p-7 text-white sm:flex-row sm:items-center sm:justify-between sm:p-9">
        <div>
          <h2 id="honest-h" className="text-2xl font-bold tracking-[-0.025em]">Predicted, never guaranteed.</h2>
          <p className="mt-2 max-w-[60ch] text-[15px] leading-relaxed text-white/75">
            Every number Hook Lab shows comes from a trained, tested model with its uncertainty beside it. Until that model is ready you get the measured evidence and no score at all.
          </p>
        </div>
        <Link href="/science" className={buttonVariants({ variant: "glass", size: "lg", className: "shrink-0" })}>
          See the science <ArrowRight className="size-4" aria-hidden="true" />
        </Link>
      </section>
    </div>
  );
}
