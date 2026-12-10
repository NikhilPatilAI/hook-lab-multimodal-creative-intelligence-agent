import { describe, expect, it } from "vitest";
import { forwardHeaders, targetPath } from "./proxy";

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
    expect(out.get("x-forwarded-for")).toBeNull();
  });

  it("sends no authorization header without a session", () => {
    expect(forwardHeaders(new Headers({ authorization: "Bearer forged" }), null).get("authorization")).toBeNull();
  });
});
