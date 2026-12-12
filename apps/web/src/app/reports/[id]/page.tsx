import type { Metadata } from "next";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";

import { ReportView } from "@/components/report/report-view";
import { buttonVariants } from "@/components/ui/button";
import { api } from "@/lib/api/server";
import { requireToken } from "@/lib/session";

export const metadata: Metadata = { title: "Report" };

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const when = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short" });

export default async function ReportPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!UUID.test(id)) notFound();
  const token = await requireToken(`/reports/${id}`);
  const { data, response } = await api(token).GET("/v1/reports/{report_id}", { params: { path: { report_id: id } } });
  if (response.status === 401) redirect(`/login?next=/reports/${id}`);
  if (!data) notFound();
  const checklist = await api(token)
    .GET("/v1/reports/{report_id}/checklist", { params: { path: { report_id: id } } })
    .then((r) => r.data ?? null)
    .catch(() => null);
  const video = data.report.timeline.video;
  return (
    <div className="mx-auto mt-10 max-w-6xl px-4 sm:mt-14 sm:px-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0">
          <p className="text-sm font-medium text-ink-3">{when.format(new Date(data.created_at))} · {video.duration_s.toFixed(1)}s · {video.width}×{video.height}</p>
          <h1 className="mt-1 truncate text-[clamp(1.7rem,4.5vw,2.6rem)] font-bold tracking-[-0.035em]">{video.filename}</h1>
        </div>
        <div className="flex gap-2">
          <Link className={buttonVariants({ variant: "glass" })} href="/videos">Your videos</Link>
          <Link className={buttonVariants()} href="/upload">Check another</Link>
        </div>
      </div>
      <div className="mt-8">
        <ReportView report={data.report} reportId={data.id} checklist={checklist} videoSrc={`/api/hl/v1/videos/${data.video_id}/file`} />
      </div>
    </div>
  );
}
