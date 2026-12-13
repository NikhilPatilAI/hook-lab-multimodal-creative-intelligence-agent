import { describe, expect, it } from "vitest";

import { captionFixes, mergeTerms, unsureWords } from "./captions";
import type { CaptionWord } from "./api/types";

const word = (index: number, text: string, low = false): CaptionWord => ({
  index,
  start: index * 0.5,
  end: index * 0.5 + 0.4,
  heard: text,
  text,
  probability: low ? 0.3 : 0.9,
  low_confidence: low,
  from_dictionary: false,
});

describe("caption review", () => {
  it("lists only unsure words, at most the cap", () => {
    const words = [word(0, "a"), word(1, "b", true), word(2, "c", true)];
    expect(unsureWords(words).map((w) => w.index)).toEqual([1, 2]);
    expect(unsureWords(words, 1).map((w) => w.index)).toEqual([1]);
  });

  it("sends only real changes, trimmed", () => {
    const words = [word(0, "hum"), word(1, "Hooklab", true)];
    expect(captionFixes(words, { 0: "hum", 1: "  Hook Lab ", 7: "x" })).toEqual([{ index: 1, text: "Hook Lab" }]);
    expect(captionFixes(words, { 1: "   " })).toEqual([]);
  });

  it("merges remembered spellings into the dictionary, newest wins", () => {
    const merged = mergeTerms([{ heard: "hooklab", write: "Hooklab" }, { heard: "doston", write: "dosto" }], [
      { heard: "HookLab", write: "Hook Lab" },
    ]);
    expect(merged).toEqual([
      { heard: "doston", write: "dosto" },
      { heard: "hooklab", write: "Hook Lab" },
    ]);
  });
});
