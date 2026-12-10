import { describe, expect, it } from "vitest";
import { STAGES, applyEvent, initialProgress } from "./stages";

describe("stage progress", () => {
  it("starts with every stage waiting", () => {
    const p = initialProgress();
    expect(p.stages.map((s) => s.state)).toEqual(STAGES.map(() => "waiting"));
    expect(p.job).toBe("queued");
  });

  it("marks stages done, cached or failed from SSE stage events", () => {
    let p = initialProgress();
    p = applyEvent(p, { stage: "job", status: "running", detail: "" });
    p = applyEvent(p, { stage: "validate", status: "ok", detail: "" });
    p = applyEvent(p, { stage: "visual", status: "ok (cached)", detail: "" });
    p = applyEvent(p, { stage: "asr", status: "degraded", detail: "no model" });
    p = applyEvent(p, { stage: "keyframes", status: "error", detail: "boom" });
    const by = Object.fromEntries(p.stages.map((s) => [s.key, s.state]));
    expect(p.job).toBe("running");
    expect(by.validate).toBe("done");
    expect(by.visual).toBe("cached");
    expect(by.asr).toBe("degraded");
    expect(by.keyframes).toBe("failed");
    expect(by.normalize).toBe("waiting");
  });

  it("counts finished stages for the progress bar and ignores unknown stages", () => {
    let p = initialProgress();
    p = applyEvent(p, { stage: "validate", status: "ok", detail: "" });
    p = applyEvent(p, { stage: "mystery", status: "ok", detail: "" });
    expect(p.finished).toBe(1);
  });

  it("score unavailable counts as finished, not failed", () => {
    const p = applyEvent(initialProgress(), { stage: "score", status: "unavailable", detail: "" });
    expect(p.stages.find((s) => s.key === "score")?.state).toBe("skipped");
  });
});
