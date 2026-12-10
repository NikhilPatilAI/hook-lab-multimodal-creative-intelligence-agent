import { describe, expect, it } from "vitest";

import type { AgentThread, Evidence, TraceEvent } from "@/lib/api/types";

import { agentError, cites, latest, rupees, steps, turnTraces } from "./agent";

const ev = (id: string, t: number | null, label = id): Evidence =>
  ({ id, t, label, kind: "x", detail: "", value: null, flag: "info" }) as unknown as Evidence;

describe("cites", () => {
  it("merges evidence at the same moment into one chip", () => {
    const evidence = [ev("ev.first_word", 3), ev("ev.leading_silence", 3), ev("ev.first_text", 2.5)];
    expect(cites(["ev.first_word", "ev.leading_silence", "ev.first_text"], evidence).map((c) => c.id)).toEqual([
      "ev.first_word",
      "ev.first_text",
    ]);
  });

  it("keeps citation order, drops unknown and repeated ids", () => {
    const evidence = [ev("ev.first_word", 3), ev("ev.first_face", null, "Face")];
    expect(cites(["ev.first_face", "ev.made_up", "ev.first_word", "ev.first_word"], evidence)).toEqual([
      { id: "ev.first_face", label: "Face", t: null },
      { id: "ev.first_word", label: "3.0s", t: 3 },
    ]);
  });
});

describe("latest", () => {
  const th = (kind: "analyze" | "chat", status: AgentThread["status"], id: string) =>
    ({ id, kind, status, report_id: "r", created_at: "", updated_at: "" }) as AgentThread;
  it("returns the newest usable thread of a kind", () => {
    const list = [th("chat", "failed", "c2"), th("analyze", "interrupted", "a1"), th("chat", "done", "c1")];
    expect(latest(list, "chat")?.id).toBe("c1");
    expect(latest(list, "analyze")?.id).toBe("a1");
    expect(latest([], "chat")).toBeNull();
  });
});

describe("steps", () => {
  it("explains tools, model calls, rejections and fallbacks in plain words", () => {
    const trace = [
      { kind: "turn", question: "why?" },
      { kind: "tool", tool: "explain_score", status: "ok", summary: "16 evidence items", duration_ms: 4 },
      { kind: "tool", tool: "render_variant", status: "forbidden" },
      { kind: "llm", status: "ok", model: "m", input_tokens: 10, output_tokens: 2, cost_inr: 0.004, violation: "number" },
      { kind: "llm", status: "ok", model: "m", input_tokens: 10, output_tokens: 2, cached: true, cost_inr: 0 },
      { kind: "llm", status: "unavailable" },
      { kind: "fallback", node: "respond" },
    ] as TraceEvent[];
    const out = steps(trace);
    expect(out.map((s) => s.title)).toEqual([
      "Read the score and evidence",
      "Blocked render_variant",
      "Answer rejected",
      "Language model",
      "No language model",
      "Template answer",
    ]);
    expect(out[0]?.detail).toBe("16 evidence items · 4 ms");
    expect(out[2]?.detail).toContain("stated a score or percentage");
    expect(out[3]?.detail).toContain("cached, free");
  });
});

describe("money and errors", () => {
  it("formats rupees without false precision", () => {
    expect(rupees(0)).toBe("₹0");
    expect(rupees(0.004)).toBe("under ₹0.01");
    expect(rupees(1.236)).toBe("₹1.24");
  });
  it("turns statuses into recoverable messages", () => {
    expect(agentError(409, null)).toContain("Reload");
    expect(agentError(422, "ask a question")).toBe("ask a question");
    expect(agentError(500, "Traceback ...")).toBe("Something went wrong on our side. Try again.");
  });
});

describe("turnTraces", () => {
  it("gives each question its own steps, with report loading in the first", () => {
    const t = (kind: string, tool?: string) => ({ kind, tool }) as TraceEvent;
    const split = turnTraces([t("tool", "a"), t("turn"), t("llm"), t("turn"), t("llm"), t("fallback")]);
    expect(split.map((s) => s.map((e) => e.kind))).toEqual([["tool", "llm"], ["llm", "fallback"]]);
  });
});
