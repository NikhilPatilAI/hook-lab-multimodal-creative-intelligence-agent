import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { VoiceManager } from "@/components/script/voice-manager";
import { requireToken } from "@/lib/session";
import { loadVoices } from "@/lib/voices-server";

export const metadata: Metadata = { title: "Creator Voice" };

export default async function VoicePage() {
  const token = await requireToken("/voice");
  const voices = await loadVoices(token);
  if (voices === "signed-out") redirect("/login?next=/voice");
  return (
    <div className="mx-auto mt-14 max-w-3xl px-4 sm:mt-20">
      <h1 className="text-[clamp(2rem,6vw,3rem)] font-bold leading-[1.05] tracking-[-0.04em]">Creator Voice</h1>
      <p className="mt-3 max-w-xl text-[15px] leading-relaxed text-ink-2">
        Upload scripts or captions you wrote. Hook Lab counts how you talk (how much Hindi you mix in, how long your lines run,
        your signature phrases) and shows Script Doctor your closest lines as examples.
      </p>
      {voices === null && (
        <p className="mt-6 rounded-2xl bg-dead-soft px-3 py-2 text-sm text-dead" role="status">
          Your voices could not be loaded right now. Reload in a minute.
        </p>
      )}
      <VoiceManager initial={voices ?? []} />
    </div>
  );
}
