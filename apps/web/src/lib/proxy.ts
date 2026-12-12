/**
 * Rules for the /api/hl proxy: which API paths the browser may reach and which headers pass.
 * The bearer token comes only from the httpOnly session cookie, never from the browser.
 */

const SEGMENT = /^[A-Za-z0-9_-]+$/;

// x-forwarded-for passes through so the API can rate limit by client IP. The API reads it from
// the right and only from trusted proxies: behind an ingress that appends the real IP, a value
// a browser makes up is skipped. Without one (local dev) the header is the browser's word.
const REQUEST_HEADERS = [
  "content-type",
  "range",
  "if-range",
  "last-event-id",
  "accept",
  "x-forwarded-for",
  // Anonymous Arena voter id (a random value the vote page keeps in the browser).
  "x-hooklab-voter",
] as const;

export const RESPONSE_HEADERS = [
  "content-type",
  "content-length",
  "content-range",
  "accept-ranges",
  "cache-control",
  "content-disposition",
  "etag",
  "last-modified",
  "x-content-type-options",
  // The Google sign in callback answers 303 to a path of the web app.
  "location",
] as const;

export function targetPath(segments: string[]): string | null {
  if (segments.length < 2 || segments[0] !== "v1" || segments[1] === "auth") return null;
  if (!segments.every((s) => SEGMENT.test(s))) return null;
  return `/${segments.join("/")}`;
}

/**
 * CSRF defence in depth on top of the SameSite=Lax cookie: a request that changes something must
 * come from a page on this same host. Reads always pass.
 */
export function writeAllowed(method: string, origin: string | null, host: string | null): boolean {
  if (method === "GET" || method === "HEAD") return true;
  if (!origin || !host) return false;
  try {
    return new URL(origin).host === host;
  } catch {
    return false;
  }
}

export function forwardHeaders(incoming: Headers, token: string | null): Headers {
  const out = new Headers();
  for (const name of REQUEST_HEADERS) {
    const value = incoming.get(name);
    if (value !== null) out.set(name, value);
  }
  if (token) out.set("authorization", `Bearer ${token}`);
  return out;
}
