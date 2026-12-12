import { describe, expect, it } from "vitest";

import { inr, meterLine, previewLine, quotaLine, resetDay, uploadLine } from "./billing";

const plan = { name: "free", label: "Free", price_inr: 0, analyses_per_month: 5, surgeon_runs_per_month: 3 } as const;

describe("billing text", () => {
  it("formats rupees", () => {
    expect(inr(499)).toBe("₹499");
    expect(inr(0.6)).toBe("₹0.60");
    expect(inr(0)).toBe("₹0");
  });

  it("names the reset day in India time", () => {
    // 18:30 UTC on 31 Dec is midnight on 1 Jan in India.
    expect(resetDay("2026-12-31T18:30:00Z")).toBe("1 Jan");
  });

  it("describes a meter", () => {
    expect(meterLine({ metric: "analyses", used: 1, limit: 5 })).toBe("1 of 5 analyses used");
    expect(meterLine({ metric: "surgeon_runs", used: 3, limit: 3 })).toBe("3 of 3 Hook Surgeon runs used");
  });

  it("previews what an upload costs before it starts", () => {
    const usage = { plan, period_end: "2026-12-31T18:30:00Z", meters: [{ metric: "analyses" as const, used: 1, limit: 5 }] };
    expect(uploadLine(usage)).toBe("This uses 1 of the 4 analyses left on your Free plan this month.");
    const spent = { ...usage, meters: [{ metric: "analyses" as const, used: 5, limit: 5 }] };
    expect(uploadLine(spent)).toBe("You have used all 5 analyses on your Free plan this month. They reset on 1 Jan.");
    const surgeon = { ...usage, meters: [{ metric: "surgeon_runs" as const, used: 2, limit: 3 }] };
    expect(quotaLine(surgeon, "surgeon_runs")).toBe("This uses your last Hook Surgeon run on your Free plan this month.");
  });

  it("previews an LLM run from measured runs only", () => {
    expect(previewLine({ kind: "chat", median_inr: 0.6, runs: 12, cap_inr: 10 })).toBe(
      "Usually about ₹0.60 (median of your last 12), never more than ₹10.",
    );
    expect(previewLine({ kind: "chat", median_inr: null, runs: 2, cap_inr: 10 })).toBe(
      "Not enough runs yet to show a typical cost. Never more than ₹10.",
    );
  });
});
