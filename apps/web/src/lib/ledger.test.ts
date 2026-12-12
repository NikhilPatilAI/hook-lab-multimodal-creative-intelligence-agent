import { describe, expect, it } from "vitest";

import type { LedgerEntry } from "@/lib/api/types";
import { countText, handleProblem, ratioText, rhoText, scatterPoints } from "@/lib/ledger";

function entry(over: Partial<LedgerEntry>): LedgerEntry {
  return {
    id: "e",
    report_id: "r",
    youtube_video_id: "v",
    title: "Short",
    published_at: "2026-12-01T00:00:00Z",
    duration_s: 20,
    predicted_rank: 60,
    predicted_low: 30,
    predicted_high: 90,
    model_version: "tier1",
    pre_registered: true,
    retention_status: "ok",
    watch_ratio_5s: 0.8,
    relative_retention_5s: 0.5,
    views: 10,
    likes: 1,
    comments: 0,
    counts_source: "youtube",
    fetched_at: null,
    ...over,
  };
}

describe("ledger", () => {
  it("plots only predictions made before posting with a measured ratio", () => {
    const points = scatterPoints([
      entry({ id: "a" }),
      entry({ id: "b", pre_registered: false }),
      entry({ id: "c", retention_status: "not_enough_views", watch_ratio_5s: null }),
    ]);
    expect(points.map((p) => p.id)).toEqual(["a"]);
    expect(points[0]).toMatchObject({ x: 60, y: 0.8 });
  });

  it("says how many Shorts are still needed and never invents a correlation", () => {
    expect(rhoText({ status: "not_enough", n: 2, rho: null, ci_low: null, ci_high: null }, 5)).toBe(
      "2 of 5 Shorts needed before Hook Lab shows a correlation.",
    );
    expect(rhoText({ status: "ok", n: 8, rho: 0.41, ci_low: -0.3, ci_high: 0.82 }, 5)).toBe(
      "Spearman 0.41 over 8 Shorts (95% interval -0.30 to 0.82).",
    );
  });

  it("validates handles and formats numbers", () => {
    expect(handleProblem("@nikhil.makes")).toBeNull();
    expect(handleProblem("no spaces")).not.toBeNull();
    expect(ratioText(null)).toBe("TBD");
    expect(ratioText(1.234)).toBe("1.23");
    expect(countText(12_345)).toBe("12K");
    expect(countText(2_500_000)).toBe("2.5M");
  });
});
