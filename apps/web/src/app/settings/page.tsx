import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { AccountPanel } from "@/components/settings/account-panel";
import { PlanPanel } from "@/components/settings/plan-panel";
import { api } from "@/lib/api/server";
import { requireToken } from "@/lib/session";

export const metadata: Metadata = { title: "Settings" };

export default async function SettingsPage() {
  const token = await requireToken("/settings");
  let usage = null;
  let status = 0;
  try {
    const { data, response } = await api(token).GET("/v1/usage");
    status = response.status;
    usage = data ?? null;
  } catch {
    usage = null;
  }
  if (status === 401) redirect("/login?next=/settings");
  return (
    <div className="mx-auto mt-14 max-w-3xl px-4 sm:mt-20">
      <h1 className="text-[clamp(2rem,6vw,3rem)] font-bold leading-[1.05] tracking-[-0.04em]">Settings</h1>
      <p className="mt-3 max-w-xl text-[15px] leading-relaxed text-ink-2">
        Your plan, what this month has used, and your data. Connect Claude or another MCP client from{" "}
        <Link className="font-semibold text-accent hover:text-accent-deep" href="/api-keys">API keys</Link>.
      </p>
      <div className="mt-8 grid gap-5">
        {usage ? (
          <PlanPanel initial={usage} />
        ) : (
          <p role="status" className="glass rounded-[var(--radius-glass)] p-5 text-[15px] text-ink-2">
            Hook Lab&apos;s API is not reachable right now, so your usage can&apos;t be shown. Try again in a moment.
          </p>
        )}
        <AccountPanel />
      </div>
    </div>
  );
}
