/** Hook Arena: the owner's poll calls, and the public voter's calls. A voter is a random id the
 * browser keeps; Hook Lab stores only its hash with the poll, never who the voter is. */

import { call } from "@/lib/agent";
import type { Poll, PollCreated, PollResults, PublicPoll } from "@/lib/api/types";

export const arenaApi = {
  create: (kind: "surgeon" | "script", runId: string, title?: string) =>
    call<PollCreated>("/v1/arena/polls", { method: "POST", body: JSON.stringify({ kind, run_id: runId, title }) }),
  list: () => call<Poll[]>("/v1/arena/polls"),
  results: (pollId: string) => call<PollResults>(`/v1/arena/polls/${pollId}`),
  close: (pollId: string) => call<undefined>(`/v1/arena/polls/${pollId}/close`, { method: "POST", body: "{}" }),
};

const VOTER_KEY = "hooklab-voter";
const VOTER = /^[A-Za-z0-9_-]{16,64}$/;

type KeyStore = Pick<Storage, "getItem" | "setItem">;

/** This browser's voter id, made once. Without storage (private mode) it lasts for the page. */
export function voterId(store: KeyStore | null, make: () => string = () => crypto.randomUUID().replaceAll("-", "")): string {
  try {
    const kept = store?.getItem(VOTER_KEY);
    if (kept && VOTER.test(kept)) return kept;
    const fresh = make();
    store?.setItem(VOTER_KEY, fresh);
    return fresh;
  } catch {
    return make();
  }
}

export class VoteHttpError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

async function publicCall(path: string, voter: string, init?: RequestInit): Promise<PublicPoll> {
  const response = await fetch(`/api/hl${path}`, {
    ...init,
    headers: { "content-type": "application/json", accept: "application/json", "x-hooklab-voter": voter },
    cache: "no-store",
  });
  if (!response.ok) {
    const messages: Record<number, string> = {
      404: "This poll does not exist.",
      409: "That vote was already counted, or the poll has closed.",
      429: "Too many votes from here. Wait a minute and try again.",
    };
    throw new VoteHttpError(response.status, messages[response.status] ?? "Something went wrong. Try again.");
  }
  return (await response.json()) as PublicPoll;
}

export const publicArena = {
  poll: (token: string, voter: string) => publicCall(`/v1/arena/public/${token}`, voter),
  vote: (token: string, voter: string, left: number, right: number, winner: number | null) =>
    publicCall(`/v1/arena/public/${token}/votes`, voter, {
      method: "POST",
      body: JSON.stringify({ left, right, winner }),
    }),
  mediaUrl: (token: string, index: number) => `/api/hl/v1/arena/public/${token}/items/${index}/media`,
};

export function pct(x: number | null | undefined): string {
  return x == null ? "TBD" : `${Math.round(x * 100)}%`;
}

/** The line under an item: a chance only once enough people compared it with the original. */
export function beatText(b: { chance: number; ci_low?: number | null; ci_high?: number | null; votes: number }, minVoters: number): string {
  const n = `${b.votes} direct ${b.votes === 1 ? "vote" : "votes"}`;
  if (b.ci_low == null || b.ci_high == null) return `${n}. A chance shows once ${minVoters} people have compared it with the original.`;
  return `Beats the original ${pct(b.chance)} (95% interval ${pct(b.ci_low)} to ${pct(b.ci_high)}) · ${n}`;
}

/** How a chance to beat the original reads: settled only when the whole interval is on one side. */
export function verdict(low: number | null | undefined, high: number | null | undefined): string {
  if (low == null || high == null) return "Not enough direct votes yet";
  if (low > 0.5) return "People prefer it";
  if (high < 0.5) return "People prefer the original";
  return "Too close to call";
}
