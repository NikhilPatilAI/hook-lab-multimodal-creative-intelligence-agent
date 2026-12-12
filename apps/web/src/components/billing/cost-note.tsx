"use client";

import { useEffect, useState } from "react";

import type { Usage } from "@/lib/api/types";
import { billingApi, previewLine, quotaLine } from "@/lib/billing";

export type CostKind = "analysis" | "surgeon" | "agent" | "chat" | "script";

// One /v1/usage read per page, shared by every note on it.
let pending: Promise<Usage | null> | null = null;

function loadUsage(): Promise<Usage | null> {
  pending ??= billingApi.usage().catch(() => null);
  return pending;
}

/** Forget the cached usage after a run, so the next note counts it. */
export function refreshUsage(): void {
  pending = null;
}

export function costText(usage: Usage, kind: CostKind): string | null {
  if (kind === "analysis") return quotaLine(usage, "analyses");
  if (kind === "surgeon") return quotaLine(usage, "surgeon_runs");
  const preview = usage.previews.find((p) => p.kind === kind);
  return preview ? previewLine(preview) : null;
}

/**
 * The cost preview shown before a run: the plan allowance it uses, or the measured median rupee
 * cost of that kind of run (never a guess). Shows nothing if usage cannot be read.
 */
export function CostNote({ kind, className = "" }: { kind: CostKind; className?: string }) {
  const [text, setText] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    void loadUsage().then((usage) => {
      if (live && usage) setText(costText(usage, kind));
    });
    return () => {
      live = false;
    };
  }, [kind]);
  if (!text) return null;
  return (
    <p className={`text-[12px] leading-snug text-ink-3 ${className}`} data-testid={`cost-${kind}`}>
      {text}
    </p>
  );
}
