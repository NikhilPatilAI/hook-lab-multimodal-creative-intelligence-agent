/** Ask Hook Lab: browser calls to the agent API (through the /api/hl proxy) and pure helpers. */

import type { AgentRun, AgentThread, Evidence, TraceEvent } from "@/lib/api/types";
import { formatSeconds } from "@/lib/evidence";

export const SUGGESTIONS = [
  "Why do viewers drop off?",
  "Is my caption readable on a phone?",
  "Mera hook boring kyun hai?",
] as const;

export class AgentHttpError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

export function agentError(status: number, detail: string | null): string {
  if (status === 401) return "Your session ended. Log in again to keep going.";
  if (status === 409) return "This run already moved on. Reload to see where it stands.";
  if (status === 503) return "Hook Lab's agent is not available right now. Try again in a minute.";
  if (status === 502) return "Hook Lab's API is not reachable right now.";
  if (detail && status < 500) return detail;
  return "Something went wrong on our side. Try again.";
}

/** A JSON call to the API through the same-origin proxy; errors become plain sentences. */
export async function call<T>(
  path: string,
  init?: RequestInit,
  describe: (status: number, detail: string | null) => string = agentError,
): Promise<T> {
  const response = await fetch(`/api/hl${path}`, {
    ...init,
    headers: { "content-type": "application/json", accept: "application/json" },
    cache: "no-store",
  });
  if (!response.ok) {
    let detail: string | null = null;
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      detail = null;
    }
    throw new AgentHttpError(response.status, describe(response.status, detail));
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const agentApi = {
  runs: (reportId: string) => call<AgentThread[]>(`/v1/reports/${reportId}/agent-runs`),
  run: (threadId: string) => call<AgentRun>(`/v1/agent-runs/${threadId}`),
  analyse: (reportId: string) =>
    call<AgentRun>(`/v1/reports/${reportId}/analysis-runs`, { method: "POST", body: "{}" }),
  resume: (threadId: string, reply: { answer?: string; approved?: boolean }) =>
    call<AgentRun>(`/v1/agent-runs/${threadId}/resume`, { method: "POST", body: JSON.stringify(reply) }),
  chat: (reportId: string, question: string, threadId: string | null) =>
    call<AgentRun>(`/v1/reports/${reportId}/chat`, {
      method: "POST",
      body: JSON.stringify(threadId ? { question, thread_id: threadId } : { question }),
    }),
};

/** The newest thread of a kind; the API lists newest first. */
export function latest(threads: AgentThread[], kind: "analyze" | "chat"): AgentThread | null {
  return threads.find((t) => t.kind === kind && t.status !== "failed") ?? null;
}

export type Cite = { id: string; label: string; t: number | null };

/** Evidence chips for cited ids, in citation order; unknown ids are dropped, never invented, and
 * two pieces of evidence at the same moment share one chip. */
export function cites(ids: string[], evidence: Evidence[]): Cite[] {
  const byId = new Map(evidence.map((e) => [e.id, e]));
  const out: Cite[] = [];
  for (const id of ids) {
    const ev = byId.get(id);
    if (!ev || out.some((c) => c.id === id)) continue;
    if (ev.t !== null && out.some((c) => c.t === ev.t)) continue;
    out.push({ id, label: ev.t === null || ev.t === undefined ? ev.label : formatSeconds(ev.t), t: ev.t ?? null });
  }
  return out;
}

export type Step = { key: string; title: string; detail: string; tone: "ok" | "warn" | "muted" };

const TOOL_NAMES: Record<string, string> = {
  extract_timeline: "Read the timeline",
  explain_score: "Read the score and evidence",
  score_hook: "Scored the hook",
  search_hook_library: "Searched the hook library",
  propose_edits: "Proposed edits",
  rewrite_hook: "Rewrote the hook",
  extract_cover_candidates: "Picked cover frames",
  generate_cover_variant: "Generated a cover",
};

const VIOLATIONS: Record<string, string> = {
  schema: "answer was not in the required shape",
  unknown_evidence: "answer cited evidence that does not exist",
  canary: "answer repeated its hidden instructions",
  number: "answer stated a score or percentage",
  too_many_tools: "asked for more than 3 tools",
  forbidden_tool: "asked for a tool it may not use here",
};

export function rupees(value: number): string {
  if (value === 0) return "₹0";
  if (value < 0.01) return "under ₹0.01";
  return `₹${value.toFixed(2)}`;
}

/** Plain-language trace steps for the trace panel. Turn markers are dropped. */
export function steps(trace: TraceEvent[]): Step[] {
  const out: Step[] = [];
  trace.forEach((e, i) => {
    const key = `${i}-${e.kind}`;
    if (e.kind === "tool") {
      const name = TOOL_NAMES[e.tool ?? ""] ?? e.tool ?? "Tool";
      const ms = e.duration_ms === null || e.duration_ms === undefined ? "" : ` · ${e.duration_ms} ms`;
      if (e.status === "forbidden") {
        out.push({ key, title: `Blocked ${e.tool}`, detail: "Not allowed at this step", tone: "warn" });
      } else if (e.status === "unavailable") {
        out.push({ key, title: name, detail: e.summary ?? "Not built yet", tone: "muted" });
      } else if (e.status === "ok") {
        out.push({ key, title: name, detail: `${e.summary ?? "done"}${e.replayed ? " · reused" : ""}${ms}`, tone: "ok" });
      } else {
        out.push({ key, title: name, detail: e.error ?? e.status ?? "failed", tone: "warn" });
      }
    } else if (e.kind === "llm") {
      if (e.status === "unavailable") {
        out.push({ key, title: "No language model", detail: "No key is set, so code writes the answer from the evidence", tone: "muted" });
      } else if (e.status === "budget") {
        out.push({ key, title: "Budget limit", detail: "The run's spending limit stopped this call", tone: "warn" });
      } else if (e.status === "error") {
        out.push({ key, title: "Language model failed", detail: e.error ?? "every model in the tier failed", tone: "warn" });
      } else {
        const tokens = `${e.input_tokens ?? 0} in, ${e.output_tokens ?? 0} out`;
        const cost = e.cached ? "cached, free" : rupees(e.cost_inr ?? 0);
        const base = `${e.model ?? "model"} · ${tokens} · ${cost}`;
        const rejected = e.violation ? VIOLATIONS[e.violation] ?? e.violation : null;
        out.push({
          key,
          title: rejected ? "Answer rejected" : "Language model",
          detail: rejected ? `${rejected} · ${base}` : base,
          tone: rejected ? "warn" : "ok",
        });
      }
    } else if (e.kind === "fallback") {
      out.push({ key, title: "Template answer", detail: "Written by code from the measured evidence", tone: "muted" });
    } else if (e.kind === "route") {
      out.push({ key, title: "Next step chosen", detail: e.reason ?? e.to ?? "", tone: "muted" });
    } else if (e.kind === "resume") {
      const detail = e.approved !== null && e.approved !== undefined ? (e.approved ? "You approved" : "You declined") : e.answered ? "You answered" : "No answer given";
      out.push({ key, title: "Resumed", detail, tone: "muted" });
    }
  });
  return out;
}

/** Split a chat thread's trace into one list per turn; steps before the first question (loading
 * the report) belong to the first turn. */
export function turnTraces(trace: TraceEvent[]): TraceEvent[][] {
  const out: TraceEvent[][] = [];
  let lead: TraceEvent[] = [];
  for (const e of trace) {
    if (e.kind === "turn") {
      out.push(out.length === 0 ? [...lead] : []);
      lead = [];
    } else if (out.length === 0) {
      lead.push(e);
    } else {
      out.at(-1)?.push(e);
    }
  }
  return out;
}

export function traceCost(trace: TraceEvent[]): number {
  return trace.reduce((sum, e) => sum + (e.kind === "llm" && !e.cached ? e.cost_inr ?? 0 : 0), 0);
}
