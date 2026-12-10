import "server-only";

import createClient from "openapi-fetch";

import { API_URL } from "@/lib/config";
import type { paths } from "./schema";

/** A typed API client for server components and actions, authorised with the session token. */
export function api(token?: string | null) {
  return createClient<paths>({
    baseUrl: API_URL,
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    cache: "no-store",
  });
}
