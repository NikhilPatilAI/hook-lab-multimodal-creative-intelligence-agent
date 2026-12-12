"use client";

import { CheckCircle2, CircleDashed, Loader2, TriangleAlert, Upload, XCircle } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { CostNote } from "@/components/billing/cost-note";
import { Button } from "@/components/ui/button";
import { call } from "@/lib/agent";
import type { UploadOut } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { type Progress, type StageState, STAGES, applyEvent, initialProgress } from "@/lib/stages";
import { ACCEPT, checkFile, uploadError } from "@/lib/upload";

type Phase =
  | { kind: "idle" }
  | { kind: "uploading"; name: string; sent: number }
  | { kind: "analysing"; name: string; progress: Progress; jobId: string; cancelling: boolean }
  | { kind: "error"; message: string };

const STATE_ICON: Record<StageState, { Icon: typeof CheckCircle2; className: string; label: string }> = {
  waiting: { Icon: CircleDashed, className: "text-ink-3", label: "Waiting" },
  running: { Icon: Loader2, className: "animate-spin text-accent", label: "Running" },
  done: { Icon: CheckCircle2, className: "text-live", label: "Done" },
  cached: { Icon: CheckCircle2, className: "text-live", label: "Done (reused)" },
  degraded: { Icon: TriangleAlert, className: "text-[#a15c00]", label: "Done with limits" },
  skipped: { Icon: CircleDashed, className: "text-ink-3", label: "Not available yet" },
  failed: { Icon: XCircle, className: "text-dead", label: "Failed" },
};

export function UploadPanel() {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const xhr = useRef<XMLHttpRequest | null>(null);
  const source = useRef<EventSource | null>(null);
  const [phase, setPhase] = useState<Phase>({ kind: "idle" });
  const [over, setOver] = useState(false);

  useEffect(() => () => { xhr.current?.abort(); source.current?.close(); }, []);

  const follow = useCallback(
    (name: string, out: UploadOut) => {
      let progress = initialProgress();
      const jobId = out.job_id;
      setPhase({ kind: "analysing", name, progress, jobId, cancelling: false });
      const es = new EventSource(`/api/hl${out.events_url}`);
      source.current = es;
      es.addEventListener("stage", (e) => {
        const data = JSON.parse((e as MessageEvent<string>).data) as { stage: string; status: string; detail: string };
        progress = applyEvent(progress, data);
        setPhase((p) => ({ kind: "analysing", name, progress, jobId, cancelling: p.kind === "analysing" && p.cancelling }));
      });
      es.addEventListener("done", (e) => {
        es.close();
        const data = JSON.parse((e as MessageEvent<string>).data) as { status: string; report_id: string | null; error: string | null };
        if (data.status === "succeeded" && data.report_id) {
          router.push(`/reports/${data.report_id}`);
        } else if (data.status === "cancelled") {
          setPhase({ kind: "error", message: "Analysis cancelled. It does not count against your plan." });
        } else {
          setPhase({ kind: "error", message: data.error ? `The analysis failed: ${data.error}` : "The analysis failed. Try another video." });
        }
      });
    },
    [router],
  );

  const start = useCallback(
    (file: File) => {
      const problem = checkFile(file.name, file.size);
      if (problem) {
        setPhase({ kind: "error", message: problem });
        return;
      }
      setPhase({ kind: "uploading", name: file.name, sent: 0 });
      const req = new XMLHttpRequest();
      xhr.current = req;
      req.open("POST", `/api/hl/v1/videos?filename=${encodeURIComponent(file.name)}`);
      req.setRequestHeader("Content-Type", "application/octet-stream");
      req.responseType = "json";
      req.upload.onprogress = (e) => {
        if (e.lengthComputable) setPhase({ kind: "uploading", name: file.name, sent: e.loaded / e.total });
      };
      req.onload = () => {
        const body = req.response as (UploadOut & { detail?: unknown }) | null;
        if (req.status === 202 && body) {
          follow(file.name, body);
        } else {
          const detail = body && typeof body.detail === "string" ? body.detail : null;
          setPhase({ kind: "error", message: uploadError(req.status, detail) });
        }
      };
      req.onerror = () => setPhase({ kind: "error", message: uploadError(0, null) });
      req.send(file);
    },
    [follow],
  );

  const cancel = () => {
    xhr.current?.abort();
    source.current?.close();
    setPhase({ kind: "idle" });
  };

  // One step: a queued job stops at once, a running one is dropped at the worker's next beat.
  const cancelAnalysis = async (jobId: string) => {
    setPhase((p) => (p.kind === "analysing" ? { ...p, cancelling: true } : p));
    try {
      const out = await call<{ job_id: string; status: string }>(`/v1/jobs/${jobId}/cancel`, { method: "POST", body: "{}" });
      if (out.status !== "cancelled") {
        // It finished first: the done event takes the creator to the report.
        setPhase((p) => (p.kind === "analysing" ? { ...p, cancelling: false } : p));
        return;
      }
      source.current?.close();
      setPhase({ kind: "error", message: "Analysis cancelled. It does not count against your plan." });
    } catch (err) {
      setPhase({ kind: "error", message: err instanceof Error ? err.message : "Could not cancel. Try again." });
    }
  };

  if (phase.kind === "uploading" || phase.kind === "analysing") {
    const uploading = phase.kind === "uploading";
    const pct = uploading ? phase.sent : (phase.progress.finished / STAGES.length);
    return (
      <div className="glass-strong rounded-[2rem] p-6 sm:p-8" aria-live="polite">
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <p className="text-sm font-medium text-ink-3">{uploading ? "Uploading" : "Analysing"}</p>
            <p className="mt-0.5 truncate text-lg font-semibold tracking-[-0.015em]">{phase.name}</p>
          </div>
          {uploading ? (
            <Button variant="glass" size="sm" onClick={cancel}>Cancel</Button>
          ) : (
            <Button variant="glass" size="sm" disabled={phase.cancelling} onClick={() => void cancelAnalysis(phase.jobId)}>
              {phase.cancelling && <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" />}
              Cancel analysis
            </Button>
          )}
        </div>
        <div className="mt-5 h-2 overflow-hidden rounded-full bg-white/70" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(pct * 100)} aria-label={uploading ? "Upload progress" : "Analysis progress"}>
          <div className="h-full rounded-full bg-accent transition-[width] duration-500 ease-[var(--ease-out-expo)]" style={{ width: `${Math.max(pct, 0.03) * 100}%` }} />
        </div>
        {uploading ? (
          <p className="mt-3 text-sm text-ink-2 tabular-nums">{Math.round(phase.sent * 100)}% sent</p>
        ) : (
          <ol className="mt-6 grid gap-2.5" data-testid="stages">
            {phase.progress.stages.map((s) => {
              const meta = STATE_ICON[s.state];
              return (
                <li key={s.key} className="flex items-center gap-3 text-[15px]" data-stage={s.key} data-state={s.state}>
                  <meta.Icon className={cn("size-5 shrink-0", meta.className)} aria-hidden="true" />
                  <span className={cn("flex-1", s.state === "waiting" ? "text-ink-3" : "text-ink")}>{s.label}</span>
                  <span className="text-[13px] text-ink-3">{meta.label}</span>
                </li>
              );
            })}
          </ol>
        )}
        {!uploading && <p className="mt-6 text-[13px] text-ink-3">A first analysis takes about a minute on a laptop CPU. Re-uploading the same file reuses the work.</p>}
      </div>
    );
  }

  return (
    <div>
      <label
        onDragEnter={(e) => { e.preventDefault(); setOver(true); }}
        onDragOver={(e) => { e.preventDefault(); setOver(true); }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setOver(false);
          const file = e.dataTransfer.files[0];
          if (file) start(file);
        }}
        className={cn(
          "glass-strong group flex cursor-pointer flex-col items-center gap-4 rounded-[2rem] border-2 border-dashed px-6 py-12 text-center transition-[transform,border-color,background-color] duration-300 ease-[var(--ease-out-expo)] sm:py-16",
          over ? "scale-[1.01] border-accent bg-white/85" : "border-white/80 hover:border-accent/50",
        )}
      >
        <span className="grid size-16 place-items-center rounded-2xl bg-accent text-white shadow-[inset_0_1px_0_rgb(255_255_255/0.35),0_14px_30px_-12px_rgb(59_76_255/0.8)] transition-transform duration-300 group-hover:-translate-y-1">
          <Upload className="size-7" strokeWidth={2.2} aria-hidden="true" />
        </span>
        <span>
          <span className="block text-xl font-semibold tracking-[-0.02em]">Drop your Reel or Short here</span>
          <span className="mt-1 block text-[15px] text-ink-2">or click to choose a file · MP4, MOV, WEBM, M4V or MKV · up to 3 minutes and 200 MB</span>
        </span>
        <input
          ref={input}
          type="file"
          accept={ACCEPT}
          className="sr-only"
          data-testid="file-input"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) start(file);
            e.target.value = "";
          }}
        />
      </label>
      <CostNote kind="analysis" className="mt-3 text-center text-[13px]" />
      {phase.kind === "error" && (
        <p role="alert" className="mt-4 rounded-2xl bg-dead-soft px-4 py-3 text-sm font-medium text-[#9b1c2c]">{phase.message}</p>
      )}
    </div>
  );
}
