"use client";

import type { CaptionWord } from "@/lib/api/types";
import { unsureWords } from "@/lib/captions";

/**
 * Caption review before Hook Surgeon burns in captions: the words speech recognition was unsure
 * of, each editable, with an option to remember the spelling for every later video. Words the
 * creator's dictionary already spelled are named, not asked about again.
 */
export function CaptionReview({
  words,
  edits,
  remember,
  onEdit,
  onRemember,
}: {
  words: CaptionWord[];
  edits: Record<number, string>;
  remember: Record<number, boolean>;
  onEdit: (index: number, text: string) => void;
  onRemember: (index: number, on: boolean) => void;
}) {
  const unsure = unsureWords(words);
  const spelled = words.filter((w) => w.from_dictionary);
  if (unsure.length === 0 && spelled.length === 0) return null;
  return (
    <details className="mt-3 rounded-2xl border border-white/60 bg-white/40 p-3" data-testid="caption-review">
      <summary className="cursor-pointer text-[13px] font-semibold text-ink">
        Check captions{unsure.length > 0 ? ` (${unsure.length} unsure ${unsure.length === 1 ? "word" : "words"})` : ""}
      </summary>
      {unsure.length > 0 && (
        <ul className="mt-3 grid gap-2.5">
          {unsure.map((w) => (
            <li key={w.index} className="grid gap-1.5 sm:grid-cols-[4.5rem_1fr_auto] sm:items-center sm:gap-3">
              <span className="text-[12px] tabular-nums text-ink-3">{w.start.toFixed(1)} s</span>
              <label className="min-w-0">
                <span className="sr-only">Caption for the word heard as {w.heard} at {w.start.toFixed(1)} seconds</span>
                <input
                  className="h-10 w-full rounded-xl border border-white/80 bg-white/80 px-3 text-sm text-ink focus:border-accent focus:outline-none focus:ring-4 focus:ring-accent/15"
                  maxLength={40}
                  value={edits[w.index] ?? w.text}
                  onChange={(e) => onEdit(w.index, e.target.value)}
                />
              </label>
              <label className="flex items-center gap-2 text-[12px] text-ink-2">
                <input
                  type="checkbox"
                  className="size-4 accent-[var(--color-accent)]"
                  checked={remember[w.index] ?? false}
                  onChange={(e) => onRemember(w.index, e.target.checked)}
                />
                Remember
              </label>
            </li>
          ))}
        </ul>
      )}
      {spelled.length > 0 && (
        <p className="mt-3 text-[12px] leading-snug text-ink-3">
          Spelled from your dictionary: {[...new Set(spelled.map((w) => w.text))].slice(0, 8).join(", ")}.
        </p>
      )}
      <p className="mt-2 text-[12px] leading-snug text-ink-3">
        Only the spelling changes; each word keeps the time it was spoken. Remembered words are fixed by themselves next time.
      </p>
    </details>
  );
}
