"use client";

import { Download, Loader2, Scissors } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { CostNote } from "@/components/billing/cost-note";
import { AskPeople } from "@/components/arena/ask-people";
import { CaptionReview } from "@/components/report/caption-review";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/field";
import type { CaptionWord, SurgeonRun, SurgeonVariant } from "@/lib/api/types";
import { captionFixes, captionsApi, mergeTerms } from "@/lib/captions";
import { cn } from "@/lib/cn";
import {
  VERDICT_LABELS,
  fileUrl,
  gainText,
  initialVariant,
  isActive,
  signed,
  surgeonApi,
  verdict,
} from "@/lib/surgeon";

const POLL_MS = 2500;

const BADGE: Record<ReturnType<typeof verdict>, string> = {
  proven: "bg-live-soft text-live",
  "not-proven": "bg-white/70 text-ink-2",
  "unlike-training": "bg-dead-soft text-dead",
  failed: "bg-white/70 text-ink-3",
};

/** Hook Surgeon: rendered edits of the creator's own video, re-scored by the trained model.
 * An edit is called proven only when every ensemble member agrees it gains more than the measured
 * noise margin; the card says "predicted" and shows the lower bound next to every gain. */
export function SurgeonCard({ reportId }: { reportId: string }) {
  const [run, setRun] = useState<SurgeonRun | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [chosen, setChosen] = useState<string | null>(null);
  const [moment, setMoment] = useState("");
  const [words, setWords] = useState<CaptionWord[]>([]);
  const [edits, setEdits] = useState<Record<number, string>>({});
  const [remember, setRemember] = useState<Record<number, boolean>>({});

  const runId = useRef<string | null>(null);

  const adopt = useCallback((next: SurgeonRun | null) => {
    setRun(next);
    // A new run numbers its variants afresh: an old selection would name a different edit.
    if (next && next.id !== runId.current) {
      runId.current = next.id;
      setChosen(null);
    }
    const result = next?.status === "succeeded" ? next.result : null;
    if (result) setChosen((c) => c ?? initialVariant(result));
  }, []);

  useEffect(() => {
    let live = true;
    surgeonApi
      .latest(reportId)
      .then((found) => { if (live) adopt(found); })
      .catch(() => undefined)
      .finally(() => { if (live) setLoaded(true); });
    return () => { live = false; };
  }, [reportId, adopt]);

  useEffect(() => {
    let live = true;
    captionsApi
      .forReport(reportId)
      .then((found) => { if (live) setWords(found.words); })
      .catch(() => undefined);
    return () => { live = false; };
  }, [reportId]);

  /** Save remembered spellings, then start the search with this video's caption fixes. */
  async function start(): Promise<SurgeonRun> {
    const fixes = captionFixes(words, edits);
    const keep = fixes.filter((f) => remember[f.index]);
    if (keep.length > 0) {
      const heard = new Map(words.map((w) => [w.index, w.heard]));
      const current = await captionsApi.dictionary();
      await captionsApi.saveDictionary(
        mergeTerms(current.terms, keep.map((f) => ({ heard: heard.get(f.index) ?? "", write: f.text }))),
      );
    }
    return surgeonApi.start(reportId, moment, fixes);
  }

  // Follow a search or an export while it runs; stop when the tab is hidden and on unmount.
  useEffect(() => {
    if (!run || !isActive(run)) return;
    const timer = window.setTimeout(() => {
      if (document.visibilityState === "hidden") { adopt({ ...run }); return; }
      surgeonApi.get(run.id).then(adopt).catch(() => undefined);
    }, POLL_MS);
    return () => window.clearTimeout(timer);
  }, [run, adopt]);

  async function act(task: () => Promise<SurgeonRun>) {
    setBusy(true);
    setError(null);
    try {
      adopt(await task());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Try again.");
    } finally {
      setBusy(false);
    }
  }

  const result = run?.status === "succeeded" ? run.result : null;
  const variants = result?.variants ?? [];
  const selected = variants.find((v) => v.id === chosen) ?? null;
  const searching = run !== null && (run.status === "queued" || run.status === "running");

  return (
    <section aria-labelledby="sg-h" className="glass rounded-[var(--radius-glass)] p-4 sm:p-5" data-testid="surgeon">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 id="sg-h" className="text-base font-semibold tracking-[-0.01em]">Hook Surgeon</h3>
          <p className="mt-1 text-[13px] leading-snug text-ink-3">
            Edits your first seconds, then scores each edit with the same model. At most two edits at once.
          </p>
          <CostNote kind="surgeon" className="mt-1" />
        </div>
        {loaded && !searching && (
          <Button size="sm" variant={result ? "glass" : "primary"} disabled={busy} onClick={() => void act(start)}>
            {busy ? <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" /> : <Scissors className="size-4" aria-hidden="true" />}
            {result ? "Run again" : "Try edits"}
          </Button>
        )}
      </div>

      {loaded && !searching && (
        <div className="mt-3">
          <Label htmlFor="sg-moment" className="text-[13px]">
            Open on a moment (optional)
          </Label>
          <Input
            id="sg-moment"
            className="mt-1 h-10 text-sm"
            maxLength={120}
            value={moment}
            onChange={(e) => setMoment(e.target.value)}
            placeholder="Words said in that moment, like: then the cake exploded"
            aria-describedby="sg-moment-help"
          />
          <p id="sg-moment-help" className="mt-1 text-[12px] leading-snug text-ink-3">
            We find these words in your speech and try opening on them. Left empty, we pick the busiest moment.
          </p>
          <CaptionReview
            words={words}
            edits={edits}
            remember={remember}
            onEdit={(i, text) => setEdits((e) => ({ ...e, [i]: text }))}
            onRemember={(i, on) => setRemember((r) => ({ ...r, [i]: on }))}
          />
        </div>
      )}

      <div aria-live="polite">
        {searching && (
          <p className="mt-4 flex items-center gap-2 text-sm text-ink-2">
            <Loader2 className="size-4 shrink-0 motion-safe:animate-spin" aria-hidden="true" />
            {run.status === "queued" ? "Waiting for a worker…" : (run.progress ?? "Rendering and scoring edits…")}
          </p>
        )}
        {run?.status === "failed" && (
          <p className="mt-4 text-sm text-dead">The search stopped: {run.error ?? "unknown error"}. Try again.</p>
        )}
        {result && result.status !== "ok" && (
          <p className="mt-4 text-sm leading-relaxed text-ink-2">{result.reason}</p>
        )}
        {run && result?.status === "ok" && (
          <>
            <p className="mt-4 text-sm leading-relaxed text-ink-2">
              {result.recommended
                ? "One edit cleared the bar. Predicted, not guaranteed."
                : "No edit cleared the bar, so we recommend none. Your hook may already be doing its job."}{" "}
              <span className="text-ink-3">
                Proven means every model in the ensemble predicts a gain above {result.noise_margin.toFixed(1)} points, the most a do-nothing edit moved the score.
              </span>
            </p>

            {result.cold_open && (
              <p className="mt-2 text-[13px] leading-snug text-ink-2" data-testid="cold-open">
                {result.cold_open.matched && result.cold_open.start_s !== null && result.cold_open.start_s !== undefined
                  ? `Your moment, "${result.cold_open.matched}", starts at ${result.cold_open.start_s.toFixed(1)} s and was tried as the cold open.`
                  : `We did not hear "${result.cold_open.phrase}" after the first 3 seconds, so the cold open used the busiest moment.`}
              </p>
            )}

            {selected?.file && result.original?.file && (
              <div className="mt-4 grid grid-cols-2 gap-3">
                <Clip label="Before" src={fileUrl(run.id, result.original.file)} score={result.original.score} />
                <Clip label="After" src={fileUrl(run.id, selected.file)} score={selected.score} />
              </div>
            )}

            <ul className="mt-4 grid gap-2">
              {variants.map((v) => (
                <VariantRow key={v.id} v={v} active={v.id === chosen} onPick={() => setChosen(v.id)} />
              ))}
            </ul>

            {selected && !selected.error && (
              <ExportRow run={run} variant={selected} busy={busy} onExport={() => void act(() => surgeonApi.exportVariant(run.id, selected.id))} />
            )}
            {result.original?.file && variants.some((v) => v.file && !v.error) && <AskPeople kind="surgeon" runId={run.id} />}
          </>
        )}
        {error && <p className="mt-3 text-sm text-dead" role="alert">{error}</p>}
      </div>
    </section>
  );
}

function Clip({ label, src, score }: { label: string; src: string; score: number | null | undefined }) {
  return (
    <figure className="min-w-0">
      <video src={src} controls playsInline preload="metadata" className="aspect-[9/16] w-full rounded-2xl bg-ink object-contain" />
      <figcaption className="mt-1.5 flex items-baseline justify-between gap-2 text-[13px]">
        <span className="font-semibold text-ink">{label}</span>
        <span className="tabular-nums text-ink-3">{score === null || score === undefined ? "n/a" : score.toFixed(1)}</span>
      </figcaption>
    </figure>
  );
}

function VariantRow({ v, active, onPick }: { v: SurgeonVariant; active: boolean; onPick: () => void }) {
  const kind = verdict(v);
  return (
    <li>
      <button
        type="button"
        onClick={onPick}
        disabled={!v.file}
        aria-pressed={active}
        className={cn(
          "w-full rounded-2xl border p-3 text-left transition-colors disabled:cursor-not-allowed",
          active ? "border-accent/40 bg-accent-soft/60" : "border-white/60 bg-white/40 hover:bg-white/65",
        )}
      >
        <span className="flex flex-wrap items-baseline justify-between gap-2">
          <span className="text-[15px] font-medium text-ink">{v.labels.join(" + ")}</span>
          <span className={cn("rounded-full px-2.5 py-0.5 text-xs font-semibold", BADGE[kind])}>{VERDICT_LABELS[kind]}</span>
        </span>
        <span className="mt-1 block text-[13px] tabular-nums text-ink-2">
          {v.error ? v.error : gainText(v.gain)}
        </span>
        {v.descriptions.length > 0 && (
          <span className="mt-1 block text-xs leading-relaxed text-ink-3">{v.descriptions.join(" ")}</span>
        )}
      </button>
    </li>
  );
}

function ExportRow({ run, variant, busy, onExport }: { run: SurgeonRun; variant: SurgeonVariant; busy: boolean; onExport: () => void }) {
  const exp = run.export?.variant_id === variant.id ? run.export : null;
  if (exp?.status === "succeeded" && exp.file) {
    return (
      <a href={fileUrl(run.id, exp.file)} download className="mt-4 inline-flex items-center gap-2 text-sm font-semibold text-accent hover:text-accent-deep">
        <Download className="size-4" aria-hidden="true" /> Download the full video
      </a>
    );
  }
  const exporting = exp?.status === "queued" || exp?.status === "running";
  return (
    <div className="mt-4 flex flex-wrap items-center gap-3">
      <Button size="sm" variant="ink" disabled={busy || exporting} onClick={onExport}>
        {exporting ? <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" /> : <Download className="size-4" aria-hidden="true" />}
        {exporting ? "Exporting…" : "Export at full quality"}
      </Button>
      <span className="text-xs text-ink-3">
        Gain {variant.gain ? signed(variant.gain.mean) : "n/a"} was measured on a 360p preview of the first {run.result?.compare_length_s?.toFixed(1) ?? "?"} s.
      </span>
      {exp?.status === "failed" && <span className="text-xs text-dead">Export failed: {exp.error ?? "unknown error"}</span>}
    </div>
  );
}
