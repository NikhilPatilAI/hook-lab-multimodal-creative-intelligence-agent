import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { LedgerView } from "@/components/ledger/ledger-view";
import { loadLedger } from "@/lib/ledger-server";
import { requireToken } from "@/lib/session";

export const metadata: Metadata = { title: "Prediction Ledger" };

type Search = { searchParams: Promise<{ error?: string; connected?: string }> };

export default async function LedgerPage({ searchParams }: Search) {
  const token = await requireToken("/ledger");
  const ledger = await loadLedger(token);
  if (ledger === "signed-out") redirect("/login?next=/ledger");
  const { error, connected } = await searchParams;
  return (
    <div className="mx-auto mt-14 max-w-3xl px-4 sm:mt-20">
      <h1 className="text-[clamp(2rem,6vw,3rem)] font-bold leading-[1.05] tracking-[-0.04em]">Prediction Ledger</h1>
      <p className="mt-3 max-w-xl text-[15px] leading-relaxed text-ink-2">
        Check Hook Lab against your own channel. Link a report you made before posting to the Short you posted, and the
        Ledger compares the prediction with what YouTube measured at 5 seconds.
      </p>
      {error && (
        <p className="mt-6 rounded-2xl bg-dead-soft px-3 py-2 text-sm text-dead" role="alert">
          {error.slice(0, 300)}
        </p>
      )}
      {connected && !error && (
        <p className="mt-6 rounded-2xl bg-live-soft px-3 py-2 text-sm text-live" role="status">
          YouTube connected, read only.
        </p>
      )}
      {ledger === null ? (
        <p className="mt-6 rounded-2xl bg-dead-soft px-3 py-2 text-sm text-dead" role="status">
          Your Ledger could not be loaded right now. Reload in a minute.
        </p>
      ) : (
        <LedgerView initial={ledger} />
      )}
    </div>
  );
}
