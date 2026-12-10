/** WebVTT captions from the transcript's word timings, so every player has captions. */

export type TimedWord = { text: string; start: number; end: number };

const MAX_WORDS = 7;
const MAX_CUE_S = 3;
const MAX_GAP_S = 1;

export function vttTime(t: number): string {
  const ms = Math.max(0, Math.round(t * 1000));
  const h = Math.floor(ms / 3_600_000);
  const m = Math.floor((ms % 3_600_000) / 60_000);
  const s = Math.floor((ms % 60_000) / 1000);
  const pad = (n: number, w = 2) => String(n).padStart(w, "0");
  return `${pad(h)}:${pad(m)}:${pad(s)}.${pad(ms % 1000, 3)}`;
}

function clean(text: string): string {
  return text
    .replace(/-->/g, "")
    .replace(/<[^>]*>/g, "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .trim();
}

export function toVtt(words: TimedWord[]): string {
  const cues: TimedWord[][] = [];
  let cue: TimedWord[] = [];
  for (const w of words) {
    const first = cue[0];
    const last = cue[cue.length - 1];
    if (
      first &&
      last &&
      (cue.length >= MAX_WORDS || w.end - first.start > MAX_CUE_S || w.start - last.end > MAX_GAP_S)
    ) {
      cues.push(cue);
      cue = [];
    }
    cue.push(w);
  }
  if (cue.length) cues.push(cue);
  const blocks = cues
    .map((c) => {
      const text = c.map((w) => clean(w.text)).filter(Boolean).join(" ");
      const first = c[0];
      const last = c[c.length - 1];
      return text && first && last ? `${vttTime(first.start)} --> ${vttTime(last.end)}\n${text}` : null;
    })
    .filter((b): b is string => b !== null);
  return blocks.length ? `WEBVTT\n\n${blocks.join("\n\n")}\n` : "WEBVTT\n";
}
