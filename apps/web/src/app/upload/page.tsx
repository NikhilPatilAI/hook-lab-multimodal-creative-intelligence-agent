import type { Metadata } from "next";

import { UploadPanel } from "@/components/upload/upload-panel";
import { requireToken } from "@/lib/session";

export const metadata: Metadata = { title: "Upload a video" };

export default async function UploadPage() {
  await requireToken("/upload");
  return (
    <div className="mx-auto mt-14 max-w-2xl px-4 sm:mt-20">
      <h1 className="text-[clamp(2rem,6vw,3rem)] font-bold leading-[1.05] tracking-[-0.04em]">Check a hook</h1>
      <p className="mt-3 text-[17px] leading-relaxed text-ink-2">Upload the final edit. You&apos;ll watch each step finish, then land on the report.</p>
      <div className="mt-8"><UploadPanel /></div>
    </div>
  );
}
