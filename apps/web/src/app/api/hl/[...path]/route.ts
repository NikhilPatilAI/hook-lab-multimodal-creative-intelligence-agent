/**
 * Same-origin proxy from the browser to the API. It adds the bearer token from the httpOnly
 * session cookie and streams bodies both ways: uploads, Server-Sent Events, video Range requests.
 */

import type { NextRequest } from "next/server";

import { API_URL } from "@/lib/config";
import { RESPONSE_HEADERS, forwardHeaders, targetPath, writeAllowed } from "@/lib/proxy";
import { SESSION_COOKIE } from "@/lib/session";

export const dynamic = "force-dynamic";

type Ctx = { params: Promise<{ path: string[] }> };

async function forward(request: NextRequest, ctx: Ctx): Promise<Response> {
  const { path } = await ctx.params;
  const target = targetPath(path);
  if (!target) return Response.json({ detail: "Not found." }, { status: 404 });
  const host = request.headers.get("x-forwarded-host") ?? request.headers.get("host");
  if (!writeAllowed(request.method, request.headers.get("origin"), host)) {
    return Response.json({ detail: "Cross-site request refused." }, { status: 403 });
  }
  const token = request.cookies.get(SESSION_COOKIE)?.value ?? null;
  const url = `${API_URL}${target}${request.nextUrl.search}`;
  const hasBody = request.method !== "GET" && request.method !== "HEAD";
  let upstream: Response;
  try {
    upstream = await fetch(url, {
      method: request.method,
      headers: forwardHeaders(request.headers, token),
      body: hasBody ? request.body : undefined,
      // Required by Node's fetch to stream a request body.
      ...(hasBody ? { duplex: "half" } : {}),
      cache: "no-store",
      redirect: "manual",
      signal: request.signal,
    } as RequestInit);
  } catch {
    return Response.json({ detail: "Hook Lab's API is not reachable right now." }, { status: 502 });
  }
  const headers = new Headers();
  for (const name of RESPONSE_HEADERS) {
    const value = upstream.headers.get(name);
    if (value !== null) headers.set(name, value);
  }
  if (headers.get("content-type")?.startsWith("text/event-stream")) {
    headers.set("cache-control", "no-cache, no-transform");
    headers.set("x-accel-buffering", "no");
  }
  return new Response(upstream.body, { status: upstream.status, headers });
}

export const GET = forward;
export const POST = forward;
export const DELETE = forward;
