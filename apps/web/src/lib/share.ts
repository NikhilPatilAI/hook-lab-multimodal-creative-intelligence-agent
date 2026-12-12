/** Share links: the owner's browser calls, and the text the public page and its cards show. */

import { call } from "@/lib/agent";
import type { PublicReport, ShareLink, ShareLinkCreated } from "@/lib/api/types";

export const shareApi = {
  create: (reportId: string) => call<ShareLinkCreated>(`/v1/reports/${reportId}/share-links`, { method: "POST", body: "{}" }),
  list: (reportId: string) => call<ShareLink[]>(`/v1/reports/${reportId}/share-links`),
  revoke: (linkId: string) => call<undefined>(`/v1/share-links/${linkId}`, { method: "DELETE" }),
};

export type Headline = { big: string; unit: string; title: string; interval: string };

/**
 * The number on a share card, read the same way as the report: a rank is a rank out of 100 and
 * never a share of viewers (ADR 0010). No score, no number.
 */
export function headline(report: PublicReport): Headline | null {
  if (report.score_status !== "ok" || report.value === null || report.value === undefined) return null;
  const lo = report.interval_90?.[0];
  const hi = report.interval_90?.[1];
  const both = lo !== undefined && hi !== undefined && lo !== null && hi !== null;
  if (report.value_kind === "hold_rate") {
    return {
      big: `${Math.round(report.value)}%`,
      unit: "",
      title: "Predicted share still watching at 5 s",
      interval: both ? `90% interval: ${Math.round(lo)}% to ${Math.round(hi)}%` : "",
    };
  }
  return {
    big: `${Math.round(report.value)}`,
    unit: "/ 100",
    title: "Hook Rank",
    interval: both ? `90% interval: ${Math.round(lo)} to ${Math.round(hi)}` : "",
  };
}

export function momentTime(t: number | null | undefined): string {
  return t === null || t === undefined ? "" : `${t.toFixed(1)} s`;
}

export function shareText(h: Headline | null): string {
  if (!h) return "My hook, checked by Hook Lab";
  return `${h.title} ${h.big}${h.unit ? ` ${h.unit}` : ""} on Hook Lab`;
}
