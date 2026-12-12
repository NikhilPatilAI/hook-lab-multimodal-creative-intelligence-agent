/** Plan, usage and cost-preview text, plus the browser calls for the test checkout. */

import { call } from "@/lib/agent";
import type { Meter, Order, Plan, Preview, Usage } from "@/lib/api/types";

const whole = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });
const paise = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function inr(value: number): string {
  return Number.isInteger(value) ? whole.format(value) : paise.format(value);
}

const day = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", timeZone: "Asia/Kolkata" });

/** The first day of the next billing month, in India time (the API's month is the IST month). */
export function resetDay(periodEnd: string): string {
  return day.format(new Date(periodEnd));
}

const NOUN: Record<Meter["metric"], string> = { analyses: "analyses", surgeon_runs: "Hook Surgeon runs" };

export function meterLine(meter: Meter): string {
  return `${meter.used} of ${meter.limit} ${NOUN[meter.metric]} used`;
}

type QuotaUsage = { plan: Plan; period_end: string; meters: Meter[] };

/** The quota half of a cost preview: which allowance a run uses, or when it comes back. */
export function quotaLine(usage: QuotaUsage, metric: Meter["metric"]): string | null {
  const meter = usage.meters.find((m) => m.metric === metric);
  if (!meter) return null;
  const noun = NOUN[metric];
  const left = Math.max(meter.limit - meter.used, 0);
  if (left === 0) {
    return `You have used all ${meter.limit} ${noun} on your ${usage.plan.label} plan this month. They reset on ${resetDay(usage.period_end)}.`;
  }
  if (left === 1) {
    const one = metric === "analyses" ? "analysis" : "Hook Surgeon run";
    return `This uses your last ${one} on your ${usage.plan.label} plan this month.`;
  }
  return `This uses 1 of the ${left} ${noun} left on your ${usage.plan.label} plan this month.`;
}

export function uploadLine(usage: QuotaUsage): string | null {
  return quotaLine(usage, "analyses");
}

/** A cost preview for a paid LLM run: the measured median when there is one, otherwise the cap. */
export function previewLine(preview: Preview): string {
  if (preview.median_inr === null || preview.median_inr === undefined) {
    return `Not enough runs yet to show a typical cost. Never more than ${inr(preview.cap_inr)}.`;
  }
  return `Usually about ${inr(preview.median_inr)} (median of your last ${preview.runs}), never more than ${inr(preview.cap_inr)}.`;
}

function billingError(status: number, detail: string | null): string {
  if (status === 401) return "Your session ended. Log in again to keep going.";
  if (detail) return detail;
  return "Hook Lab's API is not reachable right now. Try again in a moment.";
}

export const billingApi = {
  usage: () => call<Usage>("/v1/usage", undefined, billingError),
  checkout: (plan: "creator" | "agency") =>
    call<Order>("/v1/billing/checkout", { method: "POST", body: JSON.stringify({ plan }) }, billingError),
  confirm: (orderId: string) =>
    call<Usage>("/v1/billing/confirm", { method: "POST", body: JSON.stringify({ order_id: orderId }) }, billingError),
};
