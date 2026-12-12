"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { Checklist, Report } from "@/lib/api/types";
import { findings } from "@/lib/evidence";
import { toVtt } from "@/lib/vtt";

import { AskPanel } from "../agent/ask-panel";
import { DeepCheck } from "../agent/deep-check";
import { ChecklistCard } from "./checklist-card";
import { ExamplesCard } from "./examples-card";
import { FindingsList } from "./findings-list";
import { SafeArea } from "./safe-area";
import { SamplePlayer } from "./sample-player";
import { ScoreCard } from "./score-card";
import { ShareCard } from "./share-card";
import { SurgeonCard } from "./surgeon-card";
import { Timeline } from "./timeline";

type Props = { report: Report; videoSrc?: string | null; reportId?: string | null; checklist?: Checklist | null };

export function ReportView({ report, videoSrc = null, reportId = null, checklist = null }: Props) {
  const tl = report.timeline;
  const videoRef = useRef<HTMLVideoElement>(null);
  const [current, setCurrent] = useState(0);
  const [playing, setPlaying] = useState(videoSrc === null);
  const [showSafe, setShowSafe] = useState(false);
  const vertical = tl.video.height / tl.video.width >= 1.6;
  const items = useMemo(() => findings(tl.evidence, tl.window_s), [tl.evidence, tl.window_s]);
  // Blob URLs exist only in the browser: made during server rendering they break hydration and
  // the browser refuses them. The track renders without a src and gets its URL on attach.
  const vtt = useMemo(
    () => (videoSrc && tl.transcript?.words.length ? toVtt(tl.transcript.words) : null),
    [videoSrc, tl.transcript],
  );
  const attachCaptions = useCallback(
    (track: HTMLTrackElement | null) => {
      if (!track || !vtt) return;
      const url = URL.createObjectURL(new Blob([vtt], { type: "text/vtt" }));
      track.src = url;
      return () => URL.revokeObjectURL(url);
    },
    [vtt],
  );

  // Sample mode: a clock over the first seconds, looping. Real mode: follow the video element.
  useEffect(() => {
    let raf = 0;
    let last = performance.now();
    const loopEnd = Math.min(tl.video.duration_s, tl.hook_horizon_s + 1);
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const tick = (now: number) => {
      if (videoSrc) {
        const v = videoRef.current;
        if (v) setCurrent(v.currentTime);
      } else if (playing && !still) {
        setCurrent((t) => { const next = t + (now - last) / 1000; return next >= loopEnd ? 0 : next; });
      }
      last = now;
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [videoSrc, playing, tl.video.duration_s, tl.hook_horizon_s]);

  const seek = useCallback((t: number) => {
    const v = videoRef.current;
    if (v) {
      v.currentTime = t;
      void v.play().catch(() => undefined);
    } else {
      setCurrent(t);
      setPlaying(true);
    }
  }, []);

  const dead = tl.windows.filter((w) => w.dead === true).length;
  const words = tl.transcript?.text.trim() ?? "";

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,320px)_minmax(0,1fr)] lg:gap-8">
      <div className="mx-auto w-full max-w-[240px] sm:max-w-[300px] lg:max-w-[320px] lg:sticky lg:top-24 lg:self-start">
        {videoSrc ? (
          <div className="relative">
            <video
              ref={videoRef}
              className="aspect-[9/16] w-full rounded-[1.25rem] bg-[#0b0c1d] object-contain shadow-[0_30px_60px_-30px_rgb(14_15_44/0.8)]"
              src={videoSrc}
              controls
              playsInline
              preload="metadata"
              data-testid="report-video"
            >
              {vtt && <track ref={attachCaptions} kind="captions" srcLang={tl.transcript?.language ?? "en"} label="Captions" default />}
            </video>
            {vertical && showSafe && <SafeArea />}
            {vertical && (
              <button
                type="button"
                onClick={() => setShowSafe((v) => !v)}
                aria-pressed={showSafe}
                className="absolute right-3 top-3 rounded-full bg-black/55 px-3 py-1.5 text-xs font-semibold text-white backdrop-blur transition-colors hover:bg-black/70"
              >
                {showSafe ? "Hide safe area" : "Show safe area"}
              </button>
            )}
          </div>
        ) : (
          <SamplePlayer timeline={tl} current={current} playing={playing} onToggle={() => setPlaying((p) => !p)} />
        )}
      </div>

      <div className="grid min-w-0 content-start gap-4 sm:gap-5">
        <ScoreCard score={report.score} />

        <section aria-labelledby="tl-h" className="glass rounded-[var(--radius-glass)] p-4 sm:p-5">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h3 id="tl-h" className="text-base font-semibold tracking-[-0.01em]">First {tl.hook_horizon_s.toFixed(0)} seconds</h3>
            <p className="text-[13px] text-ink-3">{dead} of {tl.windows.length} moments dead · tap one to jump there</p>
          </div>
          <div className="mt-4">
            <Timeline windows={tl.windows} horizon={tl.hook_horizon_s} current={current} onSeek={seek} />
          </div>
        </section>

        <section aria-labelledby="f-h" className="glass rounded-[var(--radius-glass)] p-4 sm:p-5">
          <div className="flex items-baseline justify-between gap-2">
            <h3 id="f-h" className="text-base font-semibold tracking-[-0.01em]">What we found</h3>
            <p className="text-[13px] text-ink-3">{items.length} findings</p>
          </div>
          <div className="mt-4"><FindingsList items={items} onSeek={seek} /></div>
        </section>

        {checklist && <ChecklistCard checklist={checklist} />}

        {report.examples && <ExamplesCard examples={report.examples} />}

        {reportId && <DeepCheck reportId={reportId} evidence={tl.evidence} onSeek={seek} />}
        {reportId && <SurgeonCard reportId={reportId} />}
        {reportId && <AskPanel reportId={reportId} evidence={tl.evidence} onSeek={seek} />}
        {reportId && <ShareCard reportId={reportId} />}

        {words && (
          <section aria-labelledby="tr-h" className="glass rounded-[var(--radius-glass)] p-4 sm:p-5">
            <h3 id="tr-h" className="text-base font-semibold tracking-[-0.01em]">What is said</h3>
            <p className="mt-2 text-[15px] leading-relaxed text-ink-2">{words}</p>
          </section>
        )}

        {report.limitations.length > 0 && (
          <section aria-labelledby="lim-h" className="rounded-[var(--radius-glass)] border border-white/60 bg-white/30 p-5">
            <h3 id="lim-h" className="text-sm font-semibold text-ink-2">What this report can&apos;t tell you yet</h3>
            <ul className="mt-2 grid gap-1.5 text-[13px] leading-relaxed text-ink-2">
              {report.limitations.map((l) => <li key={l} className="flex gap-2"><span aria-hidden="true" className="mt-2 size-1 shrink-0 rounded-full bg-ink-3" />{l}</li>)}
            </ul>
          </section>
        )}
      </div>
    </div>
  );
}
