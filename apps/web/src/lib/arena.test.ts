import { describe, expect, it } from "vitest";

import { beatText, pct, verdict, voterId } from "@/lib/arena";

function memory(): Pick<Storage, "getItem" | "setItem"> & { data: Map<string, string> } {
  const data = new Map<string, string>();
  return { data, getItem: (k) => data.get(k) ?? null, setItem: (k, v) => void data.set(k, v) };
}

describe("arena", () => {
  it("keeps one voter id per browser", () => {
    const store = memory();
    const first = voterId(store, () => "a".repeat(32));
    expect(first).toBe("a".repeat(32));
    expect(voterId(store, () => "b".repeat(32))).toBe(first);
  });

  it("replaces a tampered id and survives storage that throws", () => {
    const store = memory();
    store.data.set("hooklab-voter", "<script>");
    expect(voterId(store, () => "c".repeat(32))).toBe("c".repeat(32));
    const broken = {
      getItem: () => {
        throw new Error("denied");
      },
      setItem: () => undefined,
    };
    expect(voterId(broken, () => "d".repeat(32))).toBe("d".repeat(32));
  });

  it("calls a winner only when the whole interval is on one side", () => {
    expect(verdict(0.55, 0.8)).toBe("People prefer it");
    expect(verdict(0.2, 0.45)).toBe("People prefer the original");
    expect(verdict(0.4, 0.7)).toBe("Too close to call");
    expect(verdict(null, null)).toBe("Not enough direct votes yet");
    expect(pct(0.634)).toBe("63%");
  });

  it("shows no chance until enough people compared the pair", () => {
    expect(beatText({ chance: 0.25, ci_low: null, ci_high: null, votes: 1 }, 5)).toBe(
      "1 direct vote. A chance shows once 5 people have compared it with the original.",
    );
    expect(beatText({ chance: 0.62, ci_low: 0.51, ci_high: 0.74, votes: 40 }, 5)).toBe(
      "Beats the original 62% (95% interval 51% to 74%) · 40 direct votes",
    );
  });
});
