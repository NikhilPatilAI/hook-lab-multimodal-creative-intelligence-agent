/** Script Doctor and Creator Voice: browser calls (through the /api/hl proxy) and pure helpers.
 * Every score shown comes from the API's trained text scorer; these helpers only format it. */

import { call } from "@/lib/agent";
import type { BlindTest, ScriptRun, ScriptRunSummary, Voice } from "@/lib/api/types";
import { signed } from "@/lib/surgeon";

export const MAX_DOC_CHARS = 100_000;
export const MAX_DOCS = 20;
export const ACCEPT = ".txt,.md,.srt,.vtt";
const SUFFIXES = ACCEPT.split(",");

/** Errors as sentences. Script Doctor's 404, 409 and 422 carry a reason written for the creator. */
export function scriptError(status: number, detail: string | null): string {
  if (status === 401) return "Your session ended. Log in again to keep going.";
  if (status === 429) return "You reached this hour's limit for Script Doctor. Try again later.";
  if (status === 502) return "Hook Lab's API is not reachable right now.";
  if (detail && status < 500) return detail;
  return "Something went wrong on our side. Try again.";
}

const post = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

export const scriptApi = {
  doctor: (script: string, voiceId: string | null) =>
    call<ScriptRun>("/v1/script/doctor", post({ script, voice_id: voiceId }), scriptError),
  runs: () => call<ScriptRunSummary[]>("/v1/script/runs", undefined, scriptError),
  run: (id: string) => call<ScriptRun>(`/v1/script/runs/${id}`, undefined, scriptError),
  blindTest: (runId: string) =>
    call<BlindTest>(`/v1/script/runs/${runId}/blind-test`, post({}), scriptError),
  answer: (testId: string, choice: 0 | 1) =>
    call<BlindTest>(`/v1/voice-tests/${testId}`, post({ choice }), scriptError),
};

export const voiceApi = {
  list: () => call<Voice[]>("/v1/voices", undefined, scriptError),
  create: (name: string, documents: { name: string; text: string }[]) =>
    call<Voice>("/v1/voices", post({ name, documents }), scriptError),
  remove: async (id: string) => {
    const response = await fetch(`/api/hl/v1/voices/${id}`, { method: "DELETE", cache: "no-store" });
    if (!response.ok && response.status !== 404) throw new Error("Could not delete this voice. Try again.");
  },
};

type Score = {
  text?: string;
  status: "ok" | "unavailable";
  percentile?: number | null;
  interval_90?: number[] | null;
};

export function scoreLabel(score: Score): string {
  if (score.status !== "ok" || score.percentile === null || score.percentile === undefined) return "No score";
  const [low, high] = score.interval_90 ?? [];
  if (low === undefined || high === undefined) return score.percentile.toFixed(1);
  return `${score.percentile.toFixed(1)} (90% range ${low.toFixed(1)} to ${high.toFixed(1)})`;
}

export function gainLabel(r: { gain?: number | null; gain_low?: number | null }): string {
  if (r.gain === null || r.gain === undefined) return "Not scored";
  const low = r.gain_low === null || r.gain_low === undefined ? "" : ` (at least ${signed(r.gain_low)})`;
  return `${signed(r.gain)} points${low}`;
}

export type RewriteVerdict = "beats" | "not-proven" | "unscored";

export function rewriteVerdict(r: { beats_original?: boolean; gain?: number | null; score: Score }): RewriteVerdict {
  if (r.score.status !== "ok" || r.gain === null || r.gain === undefined) return "unscored";
  return r.beats_original ? "beats" : "not-proven";
}

export const VERDICT_TEXT: Record<RewriteVerdict, string> = {
  beats: "Beats your hook",
  "not-proven": "Not proven",
  unscored: "Not scored",
};

export type Script = "roman" | "devanagari";

export function displayLine(r: { text: string; devanagari?: string | null }, script: Script): string {
  return script === "devanagari" && r.devanagari ? r.devanagari : r.text;
}

/** null when the file can be used, else the reason to show. */
export function validateDoc(name: string, chars: number): string | null {
  const lower = name.toLowerCase();
  if (!SUFFIXES.some((s) => lower.endsWith(s))) return `${name}: use text or caption files (${ACCEPT}).`;
  if (chars > MAX_DOC_CHARS) return `${name} is too long (at most ${MAX_DOC_CHARS.toLocaleString("en-IN")} characters).`;
  return null;
}
