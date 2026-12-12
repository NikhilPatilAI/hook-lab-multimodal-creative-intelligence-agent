import { describe, expect, it } from "vitest";

import { headline, momentTime, shareText } from "./share";

const base = {
  created_at: "2026-12-12T10:00:00Z",
  model_version: "tier1-v1",
  out_of_distribution: false,
  reason: "",
  duration_s: 12,
  dead_windows: 2,
  moments: [],
  timings: [],
};

describe("public share card", () => {
  it("shows a rank as a rank, never as a share of viewers", () => {
    const h = headline({ ...base, score_status: "ok", value: 71.4, value_kind: "percentile", interval_90: [60.2, 80.9] });
    expect(h).toEqual({ big: "71", unit: "/ 100", title: "Hook Rank", interval: "90% interval: 60 to 81" });
  });

  it("shows a hold rate as a percentage", () => {
    const h = headline({ ...base, score_status: "ok", value: 62, value_kind: "hold_rate", interval_90: [55, 70] });
    expect(h?.big).toBe("62%");
    expect(h?.title).toBe("Predicted share still watching at 5 s");
  });

  it("has no number when there is no score", () => {
    expect(headline({ ...base, score_status: "unavailable", value: null, value_kind: "percentile", interval_90: null })).toBeNull();
  });

  it("writes times and share text plainly", () => {
    expect(momentTime(1.234)).toBe("1.2 s");
    expect(momentTime(null)).toBe("");
    expect(shareText(null)).toBe("My hook, checked by Hook Lab");
    expect(shareText({ big: "71", unit: "/ 100", title: "Hook Rank", interval: "" })).toBe("Hook Rank 71 / 100 on Hook Lab");
  });
});
