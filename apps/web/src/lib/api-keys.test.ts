import { describe, expect, it } from "vitest";

import { claudeCodeCommand, desktopConfig, lastUsed } from "./api-keys";

const KEY = "hlk_test_0123456789";
const URL = "http://127.0.0.1:8001/mcp";

describe("desktopConfig", () => {
  it("bridges through mcp-remote with the key only in env", () => {
    const parsed = JSON.parse(desktopConfig(KEY, URL)) as {
      mcpServers: { hooklab: { command: string; args: string[]; env: Record<string, string> } };
    };
    const server = parsed.mcpServers.hooklab;
    expect(server.command).toBe("npx");
    expect(server.args).toContain(URL);
    expect(server.args.join(" ")).not.toContain(KEY);
    expect(server.args.every((a) => !a.includes(" "))).toBe(true);
    expect(server.env.HOOKLAB_AUTH).toBe(`Bearer ${KEY}`);
  });
});

describe("claudeCodeCommand", () => {
  it("adds an HTTP server with the bearer header", () => {
    expect(claudeCodeCommand(KEY, URL)).toBe(
      `claude mcp add --transport http hooklab ${URL} --header "Authorization: Bearer ${KEY}"`,
    );
  });
});

describe("lastUsed", () => {
  it("says never for an unused key", () => {
    expect(lastUsed({ id: "k", name: "n", prefix: "hlk_ab", created_at: "2026-12-10T10:00:00Z", last_used_at: null })).toBe(
      "Never used",
    );
  });
});
