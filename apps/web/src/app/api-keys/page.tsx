import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { KeysManager } from "@/components/keys/keys-manager";
import { api } from "@/lib/api/server";
import { MCP_URL } from "@/lib/config";
import { requireToken } from "@/lib/session";

export const metadata: Metadata = { title: "API keys" };

export default async function ApiKeysPage() {
  const token = await requireToken("/api-keys");
  const { data, response } = await api(token).GET("/v1/api-keys");
  if (response.status === 401) redirect("/login?next=/api-keys");
  return (
    <div className="mx-auto mt-14 max-w-3xl px-4 sm:mt-20">
      <h1 className="text-[clamp(2rem,6vw,3rem)] font-bold leading-[1.05] tracking-[-0.04em]">API keys</h1>
      <p className="mt-3 max-w-xl text-[15px] leading-relaxed text-ink-2">
        Connect Claude Desktop, Claude Code or another MCP client to your reports. A key reads this
        workspace only, and you can revoke it at any time.
      </p>
      <KeysManager initial={data ?? []} mcpUrl={MCP_URL} />
    </div>
  );
}
