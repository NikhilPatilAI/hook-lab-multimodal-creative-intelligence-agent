import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { DoctorPanel } from "@/components/script/doctor-panel";
import { requireToken } from "@/lib/session";
import { loadVoices } from "@/lib/voices-server";

export const metadata: Metadata = { title: "Script Doctor" };

export default async function ScriptPage() {
  const token = await requireToken("/script");
  const voices = await loadVoices(token);
  if (voices === "signed-out") redirect("/login?next=/script");
  return (
    <div className="mx-auto mt-14 max-w-3xl px-4 sm:mt-20">
      <h1 className="text-[clamp(2rem,6vw,3rem)] font-bold leading-[1.05] tracking-[-0.04em]">Script Doctor</h1>
      <p className="mt-3 max-w-xl text-[15px] leading-relaxed text-ink-2">
        Check a hook before you film it. Hook Lab scores the opening line with its trained model, writes five rewrites and ranks
        them with the same model. A score from text alone is rough: film the winner and upload it for the full check.
      </p>
      {voices === null && (
        <p className="mt-6 rounded-2xl bg-dead-soft px-3 py-2 text-sm text-dead" role="status">
          Your voices could not be loaded right now. Reload in a minute.
        </p>
      )}
      <DoctorPanel voices={voices ?? []} />
    </div>
  );
}
