import "server-only";

import createClient from "openapi-fetch";

import { API_URL } from "@/lib/config";
import type { paths } from "./schema";

/**
 * A typed API client for server components and actions, authorised with the session token.
 * ``forwardedFor`` passes the visitor's X-Forwarded-For on, so per-IP limits see the visitor.
 */
export function api(token?: string | null, forwardedFor?: string | null) {
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (forwardedFor) headers["X-Forwarded-For"] = forwardedFor;
  return createClient<paths>({ baseUrl: API_URL, headers, cache: "no-store" });
}
