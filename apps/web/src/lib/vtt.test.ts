import { describe, expect, it } from "vitest";
import { toVtt, vttTime } from "./vtt";

describe("vttTime", () => {
  it("formats hours, minutes, seconds and milliseconds", () => {
    expect(vttTime(0)).toBe("00:00:00.000");
    expect(vttTime(3.25)).toBe("00:00:03.250");
    expect(vttTime(3725.5)).toBe("01:02:05.500");
  });
});

describe("toVtt", () => {
  it("is a valid empty file when there are no words", () => {
    expect(toVtt([])).toBe("WEBVTT\n");
  });

  it("groups words into cues of at most 7 words or 3 seconds", () => {
    const words = Array.from({ length: 9 }, (_, i) => ({ text: `w${i}`, start: i * 0.3, end: i * 0.3 + 0.25 }));
    const vtt = toVtt(words);
    const cues = vtt.split("\n\n").slice(1);
    expect(cues).toHaveLength(2);
    expect(cues[0]).toBe("00:00:00.000 --> 00:00:02.050\nw0 w1 w2 w3 w4 w5 w6");
    expect(cues[1]).toBe("00:00:02.100 --> 00:00:02.650\nw7 w8\n");
  });

  it("starts a new cue after a pause and strips cue syntax from words", () => {
    const vtt = toVtt([
      { text: "hi", start: 0, end: 0.3 },
      { text: "-->there<b>", start: 2, end: 2.4 },
    ]);
    expect(vtt).toContain("00:00:00.000 --> 00:00:00.300\nhi");
    expect(vtt).toContain("00:00:02.000 --> 00:00:02.400\nthere");
    expect(vtt).not.toContain("<b>");
  });
});
