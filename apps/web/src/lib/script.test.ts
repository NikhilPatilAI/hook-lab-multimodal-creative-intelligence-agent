import { describe, expect, it } from "vitest";

import {
  ACCEPT,
  MAX_DOC_CHARS,
  displayLine,
  gainLabel,
  rewriteVerdict,
  scoreLabel,
  scriptError,
  validateDoc,
} from "./script";

const ok = { text: "x", status: "ok" as const, percentile: 54.2, interval_90: [8.8, 99.6] };

describe("script doctor helpers", () => {
  it("labels a score with its interval, and says plainly when there is none", () => {
    expect(scoreLabel(ok)).toBe("54.2 (90% range 8.8 to 99.6)");
    expect(scoreLabel({ text: "x", status: "unavailable", percentile: null, interval_90: null })).toBe("No score");
  });

  it("shows a gain with its lower bound and a real minus sign", () => {
    expect(gainLabel({ gain: 6.04, gain_low: 1.5 })).toBe("+6.0 points (at least +1.5)");
    expect(gainLabel({ gain: -2, gain_low: -9.1 })).toBe("−2.0 points (at least −9.1)");
    expect(gainLabel({ gain: null, gain_low: null })).toBe("Not scored");
  });

  it("calls a rewrite better only when it beats the original past the margin", () => {
    expect(rewriteVerdict({ beats_original: true, gain: 8, score: ok })).toBe("beats");
    expect(rewriteVerdict({ beats_original: false, gain: 3, score: ok })).toBe("not-proven");
    expect(rewriteVerdict({ beats_original: false, gain: null, score: { ...ok, status: "unavailable" } })).toBe(
      "unscored",
    );
  });

  it("shows Devanagari only when asked and when the line has it", () => {
    const r = { text: "Ruko, ye galti mat karo", devanagari: "रुको, ये गलती मत करो" };
    expect(displayLine(r, "roman")).toBe("Ruko, ye galti mat karo");
    expect(displayLine(r, "devanagari")).toBe("रुको, ये गलती मत करो");
    expect(displayLine({ text: "Stop scrolling", devanagari: null }, "devanagari")).toBe("Stop scrolling");
  });

  it("accepts only text and caption files within the size cap", () => {
    expect(ACCEPT).toBe(".txt,.md,.srt,.vtt");
    expect(validateDoc("ep1.SRT", 10)).toBeNull();
    expect(validateDoc("clip.mp4", 10)).toMatch(/text or caption/);
    expect(validateDoc("long.txt", MAX_DOC_CHARS + 1)).toMatch(/too long/);
  });

  it("shows the API's own reason for a refused blind test, not the agent's wording", () => {
    const reason = "Every rewrite in your voice also came out without it, so there is nothing to compare.";
    expect(scriptError(409, reason)).toBe(reason);
    expect(scriptError(401, null)).toMatch(/Log in again/);
    expect(scriptError(429, null)).toMatch(/limit/);
    expect(scriptError(500, "trace")).toBe("Something went wrong on our side. Try again.");
  });
});
