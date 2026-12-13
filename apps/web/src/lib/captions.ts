/** Caption review: browser calls and pure helpers for checking captions before Hook Surgeon. */

import { call } from "@/lib/agent";
import type { CaptionTerm, CaptionWord, Captions } from "@/lib/api/types";

export const captionsApi = {
  forReport: (reportId: string) => call<Captions>(`/v1/reports/${reportId}/captions`),
  dictionary: () => call<{ terms: CaptionTerm[] }>("/v1/captions/dictionary"),
  saveDictionary: (terms: CaptionTerm[]) =>
    call<{ terms: CaptionTerm[] }>("/v1/captions/dictionary", { method: "PUT", body: JSON.stringify({ terms }) }),
};

/** The words speech recognition was unsure of, in spoken order, at most `cap`. */
export function unsureWords(words: CaptionWord[], cap = 12): CaptionWord[] {
  return words.filter((w) => w.low_confidence).slice(0, cap);
}

/** Edits that change a word, as the Surgeon API takes them. */
export function captionFixes(words: CaptionWord[], edits: Record<number, string>): { index: number; text: string }[] {
  const byIndex = new Map(words.map((w) => [w.index, w]));
  return Object.entries(edits).flatMap(([key, value]) => {
    const w = byIndex.get(Number(key));
    const text = value.trim().replace(/\s+/g, " ");
    return w && text && text !== w.text ? [{ index: w.index, text }] : [];
  });
}

/** Add remembered spellings to the dictionary; a word heard again takes its newest spelling. */
export function mergeTerms(existing: CaptionTerm[], additions: CaptionTerm[]): CaptionTerm[] {
  const out = new Map(existing.map((t) => [t.heard.toLocaleLowerCase(), t.write]));
  for (const t of additions) out.set(t.heard.trim().toLocaleLowerCase(), t.write.trim());
  return [...out.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([heard, write]) => ({ heard, write }));
}
