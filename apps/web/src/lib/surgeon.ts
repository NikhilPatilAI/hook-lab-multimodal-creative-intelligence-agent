/** Hook Surgeon: browser calls to the surgeon API (through the /api/hl proxy) and pure helpers. */

import { AgentHttpError, call } from "@/lib/agent";
import type { SurgeonResult, SurgeonRun, SurgeonVariant } from "@/lib/api/types";

export const surgeonApi = {
  /** The latest run on a report, or null when Hook Surgeon has not run on it. */
  latest: async (reportId: string): Promise<SurgeonRun | null> => {
    try {
      return await call<SurgeonRun>(`/v1/reports/${reportId}/surgeon`);
    } catch (err) {
      if (err instanceof AgentHttpError && err.status === 404) return null;
      throw err;
    }
  },
  start: (reportId: string, coldOpen?: string, captionFixes: { index: number; text: string }[] = []) =>
    call<SurgeonRun>(`/v1/reports/${reportId}/surgeon`, {
      method: "POST",
      body: JSON.stringify({
        ...(coldOpen?.trim() ? { cold_open: coldOpen.trim() } : {}),
        ...(captionFixes.length > 0 ? { caption_fixes: captionFixes } : {}),
      }),
    }),
  get: (runId: string) => call<SurgeonRun>(`/v1/surgeon/${runId}`),
  exportVariant: (runId: string, variantId: string) =>
    call<SurgeonRun>(`/v1/surgeon/${runId}/export`, {
      method: "POST",
      body: JSON.stringify({ variant_id: variantId }),
    }),
};

/** A run's file through the proxy, which allows no dots in a path: the API adds ".mp4". */
export function fileUrl(runId: string, file: string): string {
  return `/api/hl/v1/surgeon/${runId}/files/${file.replace(/\.mp4$/, "")}`;
}

/** One decimal with a sign, and a real minus sign. */
export function signed(n: number): string {
  const text = Math.abs(n).toFixed(1);
  if (text === "0.0") return "0.0";
  return n > 0 ? `+${text}` : `\u2212${text}`;
}

export function gainText(gain: SurgeonVariant["gain"]): string {
  if (!gain) return "Not scored";
  return `${signed(gain.mean)} points (at least ${signed(gain.low)})`;
}

export type Verdict = "proven" | "not-proven" | "unlike-training" | "failed";

export function verdict(v: SurgeonVariant): Verdict {
  if (v.proven) return "proven";
  if (!v.gain) return "failed";
  if (v.out_of_distribution) return "unlike-training";
  return "not-proven";
}

export const VERDICT_LABELS: Record<Verdict, string> = {
  proven: "Proven",
  "not-proven": "Not proven",
  "unlike-training": "Unlike the training videos",
  failed: "Could not render",
};

export function initialVariant(result: Pick<SurgeonResult, "recommended" | "variants">): string | null {
  const variants = result.variants ?? [];
  if (result.recommended) return result.recommended;
  return variants.find((v) => v.file && v.gain)?.id ?? null;
}

export function isActive(run: SurgeonRun): boolean {
  if (run.status === "queued" || run.status === "running") return true;
  return run.export?.status === "queued" || run.export?.status === "running";
}
