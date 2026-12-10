import { describe, expect, it } from "vitest";
import { forwardHeaders, targetPath, writeAllowed } from "./proxy";

describe("writeAllowed", () => {
  it("lets reads through from anywhere", () => {
    expect(writeAllowed("GET", null, "app.example")).toBe(true);
    expect(writeAllowed("HEAD", "https://evil.example", "app.example")).toBe(true);
  });

  it("allows writes only from a page on the same host", () => {
    expect(writeAllowed("POST", "http://127.0.0.1:3000", "127.0.0.1:3000")).toBe(true);
    expect(writeAllowed("DELETE", "https://app.example", "app.example")).toBe(true);
  });

  it("refuses cross-site, missing or malformed origins", () => {
    expect(writeAllowed("POST", "https://evil.example", "app.example")).toBe(false);
    expect(writeAllowed("POST", "https://app.example.evil.example", "app.example")).toBe(false);
    expect(writeAllowed("DELETE", null, "app.example")).toBe(false);
    expect(writeAllowed("POST", "null", "app.example")).toBe(false);
    expect(writeAllowed("POST", "https://app.example", null)).toBe(false);
  });
});

describe("targetPath", () => {
  it("allows data routes under v1", () => {
    expect(targetPath(["v1", "videos"])).toBe("/v1/videos");
    expect(targetPath(["v1", "jobs", "4f1c7a2e-9d3b-4c1a-8e2f-0a1b2c3d4e5f", "events"])).toBe(
      "/v1/jobs/4f1c7a2e-9d3b-4c1a-8e2f-0a1b2c3d4e5f/events",
    );
  });

  it("refuses auth routes, health routes, traversal and odd segments", () => {
    expect(targetPath(["v1", "auth", "login"])).toBeNull();
    expect(targetPath(["healthz"])).toBeNull();
    expect(targetPath(["v1", "..", "admin"])).toBeNull();
    expect(targetPath(["v1", "videos%2F.."])).toBeNull();
    expect(targetPath(["v1", "a b"])).toBeNull();
    expect(targetPath([])).toBeNull();
  });
});

describe("forwardHeaders", () => {
  it("keeps only the headers the API needs and adds the bearer token", () => {
    const incoming = new Headers({
      "content-type": "application/octet-stream",
      range: "bytes=0-99",
      "last-event-id": "7",
      cookie: "hl_session=secret",
      authorization: "Bearer forged",
      "x-forwarded-for": "1.2.3.4",
    });
    const out = forwardHeaders(incoming, "hl_token");
    expect(out.get("authorization")).toBe("Bearer hl_token");
    expect(out.get("range")).toBe("bytes=0-99");
    expect(out.get("last-event-id")).toBe("7");
    expect(out.get("content-type")).toBe("application/octet-stream");
    expect(out.get("cookie")).toBeNull();
    // Passed on for per-IP rate limits. The API reads it from the right and only from trusted
    // proxies, so once the ingress appends the real IP (deployment), an invented value is ignored.
    expect(out.get("x-forwarded-for")).toBe("1.2.3.4");
  });

  it("sends no authorization header without a session", () => {
    expect(forwardHeaders(new Headers({ authorization: "Bearer forged" }), null).get("authorization")).toBeNull();
  });
});
