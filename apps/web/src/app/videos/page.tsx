import type { Metadata } from "next";
import Link from "next/link";
import { ChevronRight, Film } from "lucide-react";
import { redirect } from "next/navigation";

import { buttonVariants } from "@/components/ui/button";
import { api } from "@/lib/api/server";
import { requireToken } from "@/lib/session";

export const metadata: Metadata = { title: "Your videos" };

const when = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short" });

export default async function VideosPage() {
  const token = await requireToken("/videos");
  const { data, response } = await api(token).GET("/v1/reports");
  if (response.status === 401) redirect("/login?next=/videos");
  const reports = data ?? [];
  return (
    <div className="mx-auto mt-14 max-w-3xl px-4 sm:mt-20">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <h1 className="text-[clamp(2rem,6vw,3rem)] font-bold leading-[1.05] tracking-[-0.04em]">Your videos</h1>
        <Link className={buttonVariants({ size: "md" })} href="/upload">Upload a video</Link>
      </div>
      {reports.length === 0 ? (
        <div className="glass mt-8 rounded-[2rem] p-10 text-center">
          <Film className="mx-auto size-8 text-accent" aria-hidden="true" />
          <h2 className="mt-3 text-lg font-semibold">No videos yet</h2>
          <p className="mt-1 text-[15px] text-ink-2">Upload your next Reel before you post it and the report will show up here.</p>
        </div>
      ) : (
        <ul className="mt-8 grid gap-2.5">
          {reports.map((r) => (
            <li key={r.id}>
              <Link href={`/reports/${r.id}`} className="glass group flex items-center gap-4 rounded-3xl p-4 transition-[transform,background-color] duration-200 hover:-translate-y-0.5 hover:bg-white/70">
                <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-accent-soft text-accent"><Film className="size-5" aria-hidden="true" /></span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate font-semibold">{r.filename}</span>
                  <span className="block text-[13px] text-ink-3">{when.format(new Date(r.created_at))} · {r.duration_s.toFixed(1)}s</span>
                </span>
                <span className={r.dead_windows > 0 ? "rounded-full bg-dead-soft px-2.5 py-1 text-xs font-semibold text-[#9b1c2c]" : "rounded-full bg-live-soft px-2.5 py-1 text-xs font-semibold text-[#0a6a3c]"}>
                  {r.dead_windows > 0 ? `${r.dead_windows} dead moment${r.dead_windows === 1 ? "" : "s"}` : "No dead moments"}
                </span>
                <ChevronRight className="size-5 text-ink-3 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
