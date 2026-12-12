import "server-only";

import { api } from "@/lib/api/server";
import type { Ledger, Poll } from "@/lib/api/types";

/** "signed-out" on 401, null when the API cannot be reached, so the page renders and says so. */
export async function loadLedger(token: string): Promise<Ledger | "signed-out" | null> {
  try {
    const { data, response } = await api(token).GET("/v1/ledger");
    if (response.status === 401) return "signed-out";
    return response.ok && data ? data : null;
  } catch {
    return null;
  }
}

export async function loadPolls(token: string): Promise<Poll[] | "signed-out" | null> {
  try {
    const { data, response } = await api(token).GET("/v1/arena/polls");
    if (response.status === 401) return "signed-out";
    return response.ok ? (data ?? []) : null;
  } catch {
    return null;
  }
}
