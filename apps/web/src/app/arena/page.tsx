import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { ArenaView } from "@/components/arena/arena-view";
import { loadPolls } from "@/lib/ledger-server";
import { requireToken } from "@/lib/session";

export const metadata: Metadata = { title: "Hook Arena" };

export default async function ArenaPage() {
  const token = await requireToken("/arena");
  const polls = await loadPolls(token);
  if (polls === "signed-out") redirect("/login?next=/arena");
  return (
    <div className="mx-auto mt-14 max-w-3xl px-4 sm:mt-20">
      <h1 className="text-[clamp(2rem,6vw,3rem)] font-bold leading-[1.05] tracking-[-0.04em]">Hook Arena</h1>
      <p className="mt-3 max-w-xl text-[15px] leading-relaxed text-ink-2">
        Real people vote blind between two openings. Make a poll from a Hook Surgeon result on a{" "}
        <Link href="/videos" className="font-semibold text-accent hover:text-accent-deep">report</Link> or from{" "}
        <Link href="/script" className="font-semibold text-accent hover:text-accent-deep">Script Doctor</Link>, share the link,
        and see whether people agree with the model. Votes never change a score.
      </p>
      {polls === null ? (
        <p className="mt-6 rounded-2xl bg-dead-soft px-3 py-2 text-sm text-dead" role="status">
          Your polls could not be loaded right now. Reload in a minute.
        </p>
      ) : (
        <ArenaView initial={polls} />
      )}
    </div>
  );
}
