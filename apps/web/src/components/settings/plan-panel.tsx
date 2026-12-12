"use client";

import { Check, Loader2 } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import type { Order, Plan, Usage } from "@/lib/api/types";
import { billingApi, inr, meterLine, previewLine, resetDay } from "@/lib/billing";
import { cn } from "@/lib/cn";

const KIND_LABEL: Record<string, string> = { agent: "Diagnosis", chat: "Ask Hook Lab", script: "Script Doctor" };

function Bar({ used, limit }: { used: number; limit: number }) {
  const pct = limit > 0 ? Math.min(used / limit, 1) : 0;
  return (
    <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-white/70" role="progressbar" aria-valuemin={0} aria-valuemax={limit} aria-valuenow={used}>
      <div className={cn("h-full rounded-full", pct >= 1 ? "bg-dead" : "bg-accent")} style={{ width: `${Math.max(pct, 0.02) * 100}%` }} />
    </div>
  );
}

/** The plan, what this month has used, what runs cost, and a test checkout that charges nothing. */
export function PlanPanel({ initial }: { initial: Usage }) {
  const [usage, setUsage] = useState(initial);
  const [order, setOrder] = useState<Order | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function checkout(plan: Plan) {
    if (plan.name === "free") return;
    setBusy(plan.name);
    setError(null);
    try {
      setOrder(await billingApi.checkout(plan.name));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Checkout failed. Try again.");
    } finally {
      setBusy(null);
    }
  }

  async function confirm() {
    if (!order) return;
    setBusy("confirm");
    setError(null);
    try {
      setUsage(await billingApi.confirm(order.order_id));
      setOrder(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not confirm. Try again.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="grid gap-5">
      <section aria-labelledby="usage-h" className="glass-strong rounded-[var(--radius-glass)] p-4 sm:p-5">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 id="usage-h" className="text-base font-semibold">{usage.plan.label} plan</h2>
          <p className="text-[13px] text-ink-3">Resets on {resetDay(usage.period_end)}</p>
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          {usage.meters.map((m) => (
            <div key={m.metric} data-testid={`meter-${m.metric}`}>
              <p className="text-sm font-medium text-ink-2">{meterLine(m)}</p>
              <Bar used={m.used} limit={m.limit} />
            </div>
          ))}
          <div>
            <p className="text-sm font-medium text-ink-2">
              {inr(usage.llm_spent_inr)} of {inr(usage.llm_cap_inr)} AI spend this month
            </p>
            <Bar used={usage.llm_spent_inr} limit={usage.llm_cap_inr} />
          </div>
        </div>
        <p className="mt-4 text-[13px] leading-relaxed text-ink-3">
          The analysis itself calls no paid API ({inr(usage.analysis_api_inr)} a video, measured: it runs on CPU).
          AI spend is counted from each provider&apos;s token counts. Server compute is not metered per video yet.
        </p>
      </section>

      <section aria-labelledby="costs-h" className="glass rounded-[var(--radius-glass)] p-4 sm:p-5">
        <h2 id="costs-h" className="text-base font-semibold">What a run costs</h2>
        <p className="mt-1 text-[13px] text-ink-3">Measured from your workspace&apos;s last 30 days. Every run is capped.</p>
        <ul className="mt-3 grid gap-2 text-[14px]">
          {usage.previews.map((p) => (
            <li key={p.kind} className="flex flex-col gap-0.5 sm:flex-row sm:gap-3">
              <span className="w-32 shrink-0 font-semibold">{KIND_LABEL[p.kind] ?? p.kind}</span>
              <span className="text-ink-2">{previewLine(p)}</span>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="plans-h" className="glass rounded-[var(--radius-glass)] p-4 sm:p-5">
        <h2 id="plans-h" className="text-base font-semibold">Plans</h2>
        {!usage.payments_live && (
          <p className="mt-1 rounded-xl bg-accent-soft px-3 py-2 text-[13px] leading-snug text-ink-2">
            Payments are not live yet. Checkout here is a test: no money is charged and no card is asked for.
          </p>
        )}
        <ul className="mt-4 grid gap-3 sm:grid-cols-3">
          {usage.plans.map((plan) => {
            const current = plan.name === usage.plan.name;
            return (
              <li key={plan.name} className={cn("flex flex-col rounded-2xl border p-4", current ? "border-accent bg-white/70" : "border-white/70 bg-white/40")} data-testid={`plan-${plan.name}`}>
                <p className="font-semibold">{plan.label}</p>
                <p className="mt-1 text-2xl font-bold tracking-[-0.03em] tabular-nums">
                  {inr(plan.price_inr)}
                  <span className="ml-1 text-sm font-medium text-ink-3">a month</span>
                </p>
                <ul className="mt-2 grid gap-1 text-[13px] text-ink-2">
                  <li>{plan.analyses_per_month} analyses a month</li>
                  <li>{plan.surgeon_runs_per_month} Hook Surgeon runs a month</li>
                </ul>
                <div className="mt-auto pt-3">
                  {current ? (
                    <p className="flex items-center gap-1.5 text-sm font-semibold text-accent"><Check className="size-4" aria-hidden="true" /> Your plan</p>
                  ) : plan.name !== "free" ? (
                    <Button size="sm" variant="glass" disabled={busy !== null} onClick={() => void checkout(plan)}>
                      {busy === plan.name && <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" />}
                      Test checkout
                    </Button>
                  ) : null}
                </div>
              </li>
            );
          })}
        </ul>
        {order && (
          <div className="mt-4 rounded-2xl border border-accent/25 bg-accent-soft/70 p-4" data-testid="order">
            <p className="text-sm font-semibold">Test order for {order.plan}: {inr(order.amount_inr)}</p>
            <p className="mt-1 text-[13px] text-ink-2">{order.message}</p>
            {usage.stub_grants ? (
              <Button size="sm" className="mt-3" disabled={busy !== null} onClick={() => void confirm()}>
                {busy === "confirm" && <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" />}
                Confirm test payment
              </Button>
            ) : (
              <p className="mt-2 text-[13px] text-ink-3">Plan changes switch on when payments go live.</p>
            )}
          </div>
        )}
        {error && <p role="alert" className="mt-3 text-[13px] font-medium text-dead">{error}</p>}
      </section>
    </div>
  );
}
