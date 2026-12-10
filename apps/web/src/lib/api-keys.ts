/** API keys for MCP clients: browser calls and the setup text shown once with a new key. */

import { call } from "@/lib/agent";
import type { ApiKey, ApiKeyCreated } from "@/lib/api/types";

export const keysApi = {
  list: () => call<ApiKey[]>("/v1/api-keys"),
  create: (name: string) => call<ApiKeyCreated>("/v1/api-keys", { method: "POST", body: JSON.stringify({ name }) }),
  revoke: (id: string) => call<undefined>(`/v1/api-keys/${id}`, { method: "DELETE" }),
};

/**
 * Claude Desktop config. Desktop starts local (stdio) servers, so mcp-remote bridges to Hook Lab's
 * HTTP endpoint. The header has no space after the colon and the bearer value sits in env:
 * Claude Desktop on Windows does not escape spaces inside args.
 */
export function desktopConfig(key: string, mcpUrl: string): string {
  const config = {
    mcpServers: {
      hooklab: {
        command: "npx",
        args: ["-y", "mcp-remote", mcpUrl, "--header", "Authorization:${HOOKLAB_AUTH}"],
        env: { HOOKLAB_AUTH: `Bearer ${key}` },
      },
    },
  };
  return JSON.stringify(config, null, 2);
}

/** Claude Code speaks Streamable HTTP itself, so it needs only the URL and the header. */
export function claudeCodeCommand(key: string, mcpUrl: string): string {
  return `claude mcp add --transport http hooklab ${mcpUrl} --header "Authorization: Bearer ${key}"`;
}

const when = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short" });

export function lastUsed(key: ApiKey): string {
  return key.last_used_at ? `Last used ${when.format(new Date(key.last_used_at))}` : "Never used";
}
