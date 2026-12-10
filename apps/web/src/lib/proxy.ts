/**
 * Rules for the /api/hl proxy: which API paths the browser may reach and which headers pass.
 * The bearer token comes only from the httpOnly session cookie, never from the browser.
 */

const SEGMENT = /^[A-Za-z0-9_-]+$/;

const REQUEST_HEADERS = ["content-type", "range", "if-range", "last-event-id", "accept"] as const;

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
] as const;

export function targetPath(segments: string[]): string | null {
  if (segments.length < 2 || segments[0] !== "v1" || segments[1] === "auth") return null;
  if (!segments.every((s) => SEGMENT.test(s))) return null;
  return `/${segments.join("/")}`;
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
