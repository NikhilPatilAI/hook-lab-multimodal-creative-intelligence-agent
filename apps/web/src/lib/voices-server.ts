import "server-only";

import { api } from "@/lib/api/server";
import type { Voice } from "@/lib/api/types";

/** The workspace's voices for a server page: "signed-out" on 401, null when the API cannot be
 * reached or fails, so the page still renders and says so instead of crashing. */
export async function loadVoices(token: string): Promise<Voice[] | "signed-out" | null> {
  try {
    const { data, response } = await api(token).GET("/v1/voices");
    if (response.status === 401) return "signed-out";
    return response.ok ? (data ?? []) : null;
  } catch {
    return null;
  }
}
