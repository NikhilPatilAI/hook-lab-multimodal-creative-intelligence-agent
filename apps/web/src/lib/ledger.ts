/** Prediction Ledger: the owner's browser calls and the words the page shows. The observed number
 * is YouTube's watch ratio at 5 s (audienceWatchRatio), never a share of viewers, and the
 * prediction is a Hook Rank out of 100 (ADR 0010); the page compares their order, not their size. */

import { call } from "@/lib/agent";
import type { Correlation, LedgerEntry, Shorts } from "@/lib/api/types";

export const ledgerApi = {
  connect: () => call<{ url: string }>("/v1/youtube/connect", { method: "POST", body: "{}" }),
  disconnect: () => call<undefined>("/v1/youtube/connection", { method: "DELETE" }),
  setHandle: (handle: string) =>
    call<undefined>("/v1/ledger/handle", { method: "POST", body: JSON.stringify({ handle }) }),
  clearHandle: () => call<undefined>("/v1/ledger/handle", { method: "DELETE" }),
  shorts: () => call<Shorts>("/v1/ledger/shorts"),
  link: (reportId: string, videoId: string) =>
    call<LedgerEntry>("/v1/ledger/entries", {
      method: "POST",
      body: JSON.stringify({ report_id: reportId, video_id: videoId }),
    }),
  unlink: (entryId: string) => call<undefined>(`/v1/ledger/entries/${entryId}`, { method: "DELETE" }),
  refresh: () => call<LedgerEntry[]>("/v1/ledger/refresh", { method: "POST", body: "{}" }),
};

const HANDLE = /^(@[A-Za-z0-9._-]{3,30}|UC[A-Za-z0-9_-]{22})$/;

export function handleProblem(value: string): string | null {
  return HANDLE.test(value.trim()) ? null : "Use your channel handle, such as @yourname, or its UC... id.";
}

export const RETENTION_LABEL: Record<LedgerEntry["retention_status"], string> = {
  ok: "Measured",
  pending: "Waiting for YouTube",
  not_enough_views: "Not enough views yet",
  too_short: "Shorter than 5 s",
  not_connected: "Connect YouTube for retention",
  error: "YouTube did not answer",
};

/** The points on the scatter: entries predicted before posting with a measured watch ratio. */
export function scatterPoints(entries: LedgerEntry[]): { id: string; x: number; y: number; title: string }[] {
  return entries.flatMap((e) =>
    e.pre_registered && e.retention_status === "ok" && e.predicted_rank != null && e.watch_ratio_5s != null
      ? [{ id: e.id, x: e.predicted_rank, y: e.watch_ratio_5s, title: e.title }]
      : [],
  );
}

export function rhoText(c: Correlation, minPoints: number): string {
  if (c.status === "not_enough") return `${c.n} of ${minPoints} Shorts needed before Hook Lab shows a correlation.`;
  if (c.status === "no_variation" || c.rho == null) return `${c.n} Shorts, but they do not vary enough to rank.`;
  const ci =
    c.ci_low != null && c.ci_high != null ? ` (95% interval ${c.ci_low.toFixed(2)} to ${c.ci_high.toFixed(2)})` : "";
  return `Spearman ${c.rho.toFixed(2)} over ${c.n} Shorts${ci}.`;
}

export function ratioText(x: number | null | undefined): string {
  return x == null ? "TBD" : x.toFixed(2);
}

export function countText(x: number | null | undefined): string {
  if (x == null) return "TBD";
  if (x >= 1_000_000) return `${(x / 1_000_000).toFixed(1)}M`;
  if (x >= 10_000) return `${Math.round(x / 1000)}K`;
  return x.toLocaleString("en-IN");
}
