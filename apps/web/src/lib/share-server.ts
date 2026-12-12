import "server-only";

import { headers } from "next/headers";

import { api } from "@/lib/api/server";
import type { PublicReport } from "@/lib/api/types";

// secrets.token_urlsafe(24): 32 URL-safe characters. Anything else is not worth a request.
const TOKEN = /^[A-Za-z0-9_-]{16,64}$/;

/** The public projection of a shared report, or null for an unknown, revoked or malformed token. */
export async function fetchPublic(token: string): Promise<PublicReport | null> {
  if (!TOKEN.test(token)) return null;
  const forwarded = (await headers()).get("x-forwarded-for");
  try {
    const { data } = await api(null, forwarded).GET("/v1/share/{share_token}", {
      params: { path: { share_token: token } },
    });
    return data ?? null;
  } catch {
    return null;
  }
}
