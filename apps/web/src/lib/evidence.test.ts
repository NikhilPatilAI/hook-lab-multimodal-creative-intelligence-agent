import { describe, expect, it } from "vitest";
import { findings, formatSeconds, type EvidenceIn } from "./evidence";

const ev = (over: Partial<EvidenceIn>): EvidenceIn => ({
  id: "ev.x",
  kind: "motion_5s",
  label: "x",
  t: null,
  value: null,
  unit: "",
  detail: "",
  ...over,
});

describe("formatSeconds", () => {
  it("prints one decimal and an s", () => {
    expect(formatSeconds(2.5)).toBe("2.5s");
    expect(formatSeconds(0)).toBe("0.0s");
  });
});

describe("findings", () => {
  it("merges consecutive dead windows into one flagged finding", () => {
    const out = findings([
      ev({ id: "ev.dead.w00", kind: "dead_window", t: 0, value: 0 }),
      ev({ id: "ev.dead.w01", kind: "dead_window", t: 0.5, value: 0 }),
      ev({ id: "ev.dead.w02", kind: "dead_window", t: 1.0, value: 0 }),
      ev({ id: "ev.dead.w05", kind: "dead_window", t: 2.5, value: 0 }),
    ], 0.5);
    expect(out).toHaveLength(2);
    expect(out[0]).toMatchObject({ t: 0, flag: "warn", title: "Nothing happens from 0.0s to 1.5s", ids: ["ev.dead.w00", "ev.dead.w01", "ev.dead.w02"] });
    expect(out[1]).toMatchObject({ t: 2.5, title: "Nothing happens from 2.5s to 3.0s" });
  });

  it("flags text under the platform UI only when a line is covered", () => {
    const covered = findings([ev({ kind: "safe_zone", t: 2.5, value: 1, detail: "1 of 1 lines" })], 0.5);
    const clear = findings([ev({ kind: "safe_zone", t: null, value: 0 })], 0.5);
    expect(covered[0]?.flag).toBe("warn");
    expect(clear[0]?.flag).toBe("ok");
  });

  it("flags a late first word and long leading silence", () => {
    const out = findings([
      ev({ kind: "first_word", t: 3, value: 3 }),
      ev({ kind: "leading_silence", t: 3, value: 3 }),
      ev({ kind: "first_word", t: 0.4, value: 0.4 }),
    ], 0.5);
    expect(out.map((f) => f.flag)).toEqual(["warn", "warn", "ok"]);
  });

  it("flags low contrast and keeps readable text as ok", () => {
    expect(findings([ev({ kind: "text_contrast", t: 1, value: 2.1 })], 0.5)[0]?.flag).toBe("warn");
    expect(findings([ev({ kind: "text_contrast", t: 1, value: 11.1 })], 0.5)[0]?.flag).toBe("ok");
  });

  it("puts warnings first, then by time, and missing values become info", () => {
    const out = findings([
      ev({ id: "a", kind: "motion_5s", t: null, value: 0.2 }),
      ev({ id: "b", kind: "first_face", t: null, value: null, detail: "No face." }),
      ev({ id: "c", kind: "first_word", t: 4, value: 4 }),
    ], 0.5);
    expect(out.map((f) => f.ids[0])).toEqual(["c", "a", "b"]);
    expect(out[2]?.flag).toBe("info");
  });
});
