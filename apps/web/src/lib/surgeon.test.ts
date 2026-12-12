import { describe, expect, it } from "vitest";

import type { SurgeonResult, SurgeonRun, SurgeonVariant } from "@/lib/api/types";

import { fileUrl, gainText, initialVariant, isActive, signed, verdict } from "./surgeon";

const variant = (over: Partial<SurgeonVariant>): SurgeonVariant => ({
  id: "var1",
  edits: [{ kind: "punch_in", start_s: 0, length_s: 0, factor: 1, text: "" }],
  labels: ["Punch-in zoom"],
  descriptions: ["Zoom in"],
  score: 50,
  gain: { mean: 2, low: -1, high: 5 },
  out_of_distribution: false,
  proven: false,
  error: null,
  file: "v1.mp4",
  ...over,
});

describe("surgeon", () => {
  it("serves files by bare name through the proxy", () => {
    expect(fileUrl("abc", "v12.mp4")).toBe("/api/hl/v1/surgeon/abc/files/v12");
    expect(fileUrl("abc", "original.mp4")).toBe("/api/hl/v1/surgeon/abc/files/original");
  });

  it("signs numbers with a real minus and one decimal", () => {
    expect(signed(5.04)).toBe("+5.0");
    expect(signed(-0.44)).toBe("\u22120.4");
    expect(signed(0)).toBe("0.0");
  });

  it("states a gain with its lower bound", () => {
    expect(gainText({ mean: 6.2, low: 1.3, high: 9 })).toBe("+6.2 points (at least +1.3)");
    expect(gainText(null)).toBe("Not scored");
  });

  it("says why a variant is or is not recommended", () => {
    expect(verdict(variant({ proven: true }))).toBe("proven");
    expect(verdict(variant({ out_of_distribution: true }))).toBe("unlike-training");
    expect(verdict(variant({ gain: null, error: "render failed", file: null }))).toBe("failed");
    expect(verdict(variant({}))).toBe("not-proven");
  });

  it("opens on the recommended variant, else the best that rendered", () => {
    const result = {
      recommended: "var2",
      variants: [variant({ id: "var1" }), variant({ id: "var2", proven: true })],
    } as SurgeonResult;
    expect(initialVariant(result)).toBe("var2");
    expect(initialVariant({ ...result, recommended: null })).toBe("var1");
    expect(initialVariant({ ...result, recommended: null, variants: [] })).toBeNull();
  });

  it("knows when to keep polling", () => {
    const run = { status: "running", export: null } as unknown as SurgeonRun;
    expect(isActive(run)).toBe(true);
    expect(isActive({ ...run, status: "succeeded" })).toBe(false);
    const exporting = { ...run, status: "succeeded", export: { variant_id: "var1", status: "queued", file: null, error: null } } as SurgeonRun;
    expect(isActive(exporting)).toBe(true);
  });
});
