"use client";

import { Link2, Loader2, PlayCircle, RefreshCw, Trash2, Unplug } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/field";
import type { Ledger, LedgerEntry, Shorts } from "@/lib/api/types";
import { RETENTION_LABEL, countText, handleProblem, ledgerApi, ratioText, rhoText, scatterPoints } from "@/lib/ledger";

/** The Ledger: connect, pick a Short, link it to a report, and see rank against watch ratio. */
export function LedgerView({ initial }: { initial: Ledger }) {
  const [ledger, setLedger] = useState<Ledger>(initial);
  const [shorts, setShorts] = useState<Shorts | null>(null);
  const [handle, setHandle] = useState(initial.handle ?? "");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function act(name: string, task: () => Promise<void>) {
    setBusy(name);
    setError(null);
    try {
      await task();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Try again.");
    } finally {
      setBusy(null);
    }
  }

  const reload = () => window.location.reload();
  const cal = ledger.calibration;
  const points = scatterPoints(ledger.entries);

  return (
    <div className="mt-8 grid gap-5">
      <section aria-labelledby="ledger-source" className="glass-strong rounded-[var(--radius-glass)] p-5 sm:p-6">
        <h2 id="ledger-source" className="text-lg font-semibold tracking-[-0.01em]">Your channel</h2>
        {ledger.connection ? (
          <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
            <p className="text-[15px] text-ink-2">
              Connected to <span className="font-semibold text-ink">{ledger.connection.channel_title}</span>, read only.
            </p>
            <Button size="sm" variant="ghost" disabled={busy !== null} onClick={() => void act("disconnect", async () => { await ledgerApi.disconnect(); reload(); })}>
              <Unplug className="size-4" aria-hidden="true" /> Disconnect
            </Button>
          </div>
        ) : ledger.google_ready ? (
          <div className="mt-2">
            <p className="text-[15px] leading-relaxed text-ink-2">
              Hook Lab asks Google for read-only access to your channel and its analytics, nothing else. Tokens are
              encrypted, and Disconnect revokes them.
            </p>
            <Button className="mt-3" size="sm" variant="ink" disabled={busy !== null} onClick={() => void act("connect", async () => { const { url } = await ledgerApi.connect(); window.location.assign(url); })}>
              {busy === "connect" ? <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" /> : <PlayCircle className="size-4" aria-hidden="true" />}
              Connect YouTube
            </Button>
          </div>
        ) : (
          <p className="mt-2 text-[15px] leading-relaxed text-ink-2">
            YouTube sign in is not set up on this server yet{ledger.google_reason ? `: ${ledger.google_reason}` : "."}
          </p>
        )}

        {!ledger.connection && ledger.monid_ready && (
          <form
            className="mt-4 grid gap-2 border-t border-white/60 pt-4"
            onSubmit={(e) => {
              e.preventDefault();
              const problem = handleProblem(handle);
              if (problem) return setError(problem);
              void act("handle", async () => { await ledgerApi.setHandle(handle.trim()); setLedger({ ...ledger, handle: handle.trim() }); });
            }}
          >
            <Label htmlFor="handle">Or just your channel handle, for public counts</Label>
            <p className="text-[13px] text-ink-3">Views, likes and comments only. Retention needs the YouTube connection.</p>
            <div className="flex gap-2">
              <Input id="handle" value={handle} onChange={(e) => setHandle(e.target.value)} placeholder="@yourname" autoComplete="off" />
              <Button size="sm" variant="glass" type="submit" disabled={busy !== null}>Save</Button>
            </div>
          </form>
        )}

        {(ledger.connection || ledger.handle) && (
          <Button className="mt-4" size="sm" variant="glass" disabled={busy !== null} onClick={() => void act("shorts", async () => setShorts(await ledgerApi.shorts()))}>
            {busy === "shorts" ? <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" /> : <Link2 className="size-4" aria-hidden="true" />}
            Show my recent Shorts
          </Button>
        )}
        {error && <p className="mt-3 text-sm text-dead" role="alert">{error}</p>}
      </section>

      {shorts && <ShortsList shorts={shorts} busy={busy !== null} onLink={(r, v) => void act(`link-${v}`, async () => { await ledgerApi.link(r, v); reload(); })} />}

      <section aria-labelledby="ledger-cal" className="glass-strong rounded-[var(--radius-glass)] p-5 sm:p-6">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 id="ledger-cal" className="text-lg font-semibold tracking-[-0.01em]">How well Hook Lab ranks your Shorts</h2>
          {ledger.entries.length > 0 && (
            <Button size="sm" variant="ghost" disabled={busy !== null} onClick={() => void act("refresh", async () => { await ledgerApi.refresh(); reload(); })}>
              <RefreshCw className={busy === "refresh" ? "size-4 motion-safe:animate-spin" : "size-4"} aria-hidden="true" /> Refresh numbers
            </Button>
          )}
        </div>
        <p className="mt-2 text-[15px] text-ink" data-testid="ledger-rho">{rhoText(cal.retention, cal.min_points)}</p>
        <p className="mt-1 text-[13px] leading-relaxed text-ink-3">
          Only reports made before the Short was posted count{cal.excluded_after_posting > 0 ? ` (${cal.excluded_after_posting} made after posting are left out)` : ""}.
          Rank is out of 100 among Spotlight videos; watch ratio is YouTube&apos;s average share of the video watched at 5 s, which can go above 1 when people replay. It is not the share of viewers still watching.
          {cal.half_width != null && ` With ${cal.retention.n} Shorts the interval on Spearman is about ±${cal.half_width.toFixed(2)} wide.`}
          {` About ${cal.posts_for_0_2} Shorts would pin it to ±0.2.`}
        </p>
        {cal.views.status === "ok" && cal.views.rho != null && (
          <p className="mt-2 text-[13px] text-ink-2">Against views instead (a weaker signal, reach not retention): Spearman {cal.views.rho.toFixed(2)} over {cal.views.n}.</p>
        )}
        {points.length > 0 && <Scatter points={points} />}
        {ledger.entries.length > 0 ? <EntryList entries={ledger.entries} busy={busy !== null} onUnlink={(id) => void act(`unlink-${id}`, async () => { await ledgerApi.unlink(id); reload(); })} /> : (
          <p className="mt-4 text-sm text-ink-3">
            No Shorts linked yet. Analyse a video <Link href="/upload" className="font-semibold text-accent hover:text-accent-deep">before you post it</Link>, post it, then link it here.
          </p>
        )}
      </section>

      <section aria-labelledby="ledger-own" className="glass-strong rounded-[var(--radius-glass)] p-5 sm:p-6" data-testid="ledger-outliers">
        <h2 id="ledger-own" className="text-lg font-semibold tracking-[-0.01em]">Your own outliers</h2>
        {ledger.outliers.status === "not_enough_posts" ? (
          <p className="mt-2 text-[15px] text-ink-2">
            Not enough measured Shorts yet: {ledger.outliers.n} of {ledger.outliers.needed}. Your own baseline needs at least {ledger.outliers.needed}.
          </p>
        ) : (
          <>
            <p className="mt-2 text-[15px] text-ink">
              {ledger.outliers.above.length + ledger.outliers.below.length === 0
                ? `None of your ${ledger.outliers.n} measured Shorts is far from your usual.`
                : `Against your own usual watch ratio at 5 s of ${ledger.outliers.median?.toFixed(2)}, over ${ledger.outliers.n} Shorts:`}
            </p>
            {ledger.outliers.above.length > 0 && <OutlierList label="Held far better than usual" items={ledger.outliers.above} />}
            {ledger.outliers.below.length > 0 && <OutlierList label="Held far worse than usual" items={ledger.outliers.below} />}
          </>
        )}
        <p className="mt-3 text-[13px] leading-relaxed text-ink-3">
          Far means more than {ledger.outliers.threshold} robust deviations from your median, using medians so one viral Short does not move the baseline. It compares you with yourself and says nothing about why; open the Short&apos;s report to look for a reason.
        </p>
      </section>
    </div>
  );
}

function ShortsList({ shorts, busy, onLink }: { shorts: Shorts; busy: boolean; onLink: (reportId: string, videoId: string) => void }) {
  return (
    <section aria-labelledby="ledger-shorts" className="glass-strong rounded-[var(--radius-glass)] p-5 sm:p-6">
      <h2 id="ledger-shorts" className="text-lg font-semibold tracking-[-0.01em]">Recent Shorts</h2>
      {shorts.note && <p className="mt-1 text-[13px] text-ink-3">{shorts.note}</p>}
      {shorts.shorts.length === 0 ? (
        <p className="mt-3 text-sm text-ink-3">No Shorts found among your recent uploads.</p>
      ) : (
        <ul className="mt-3 grid gap-2">
          {shorts.shorts.map((s) => (
            <li key={s.video_id} className="rounded-2xl border border-white/60 bg-white/40 p-3">
              <p className="text-[15px] font-medium text-ink">{s.title}</p>
              <p className="mt-0.5 text-[13px] tabular-nums text-ink-3">
                {s.published_at ? new Date(s.published_at).toLocaleDateString("en-IN", { day: "numeric", month: "short" }) : "Unknown date"}
                {s.duration_s != null && ` · ${Math.round(s.duration_s)} s`} · {countText(s.views)} views
              </p>
              {s.linked_entry ? (
                <p className="mt-2 text-xs font-semibold text-live">Linked</p>
              ) : s.suggested_reports[0] ? (
                <Button className="mt-2" size="sm" variant="glass" disabled={busy} onClick={() => onLink(s.suggested_reports[0] as string, s.video_id)}>
                  Link to the matching report
                </Button>
              ) : (
                <p className="mt-2 text-xs text-ink-3">No report of the same length made before it was posted.</p>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Scatter({ points }: { points: { id: string; x: number; y: number; title: string }[] }) {
  const maxY = Math.max(1, ...points.map((p) => p.y));
  const W = 320;
  const H = 200;
  const pad = 30;
  const sx = (x: number) => pad + (x / 100) * (W - pad - 8);
  const sy = (y: number) => H - pad - (y / maxY) * (H - pad - 8);
  return (
    <figure className="mt-4">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full max-w-md" role="img" aria-label={`${points.length} Shorts: Hook Rank against watch ratio at 5 seconds`}>
        <line x1={pad} y1={H - pad} x2={W - 8} y2={H - pad} stroke="currentColor" className="text-ink-3/40" />
        <line x1={pad} y1={8} x2={pad} y2={H - pad} stroke="currentColor" className="text-ink-3/40" />
        <text x={(W + pad) / 2} y={H - 8} textAnchor="middle" className="fill-ink-3 text-[10px]">Hook Rank (predicted)</text>
        <text x={10} y={(H - pad) / 2} textAnchor="middle" transform={`rotate(-90 10 ${(H - pad) / 2})`} className="fill-ink-3 text-[10px]">Watch ratio at 5 s</text>
        {points.map((p) => (
          <circle key={p.id} cx={sx(p.x)} cy={sy(p.y)} r={5} className="fill-accent/80">
            <title>{`${p.title}: rank ${Math.round(p.x)}, ratio ${p.y.toFixed(2)}`}</title>
          </circle>
        ))}
      </svg>
    </figure>
  );
}

function EntryList({ entries, busy, onUnlink }: { entries: LedgerEntry[]; busy: boolean; onUnlink: (id: string) => void }) {
  return (
    <ul className="mt-4 grid gap-2">
      {entries.map((e) => (
        <li key={e.id} className="flex items-start justify-between gap-3 rounded-2xl border border-white/60 bg-white/40 p-3">
          <div className="min-w-0">
            <Link href={`/reports/${e.report_id}`} className="block truncate text-[15px] font-medium text-ink hover:text-accent">{e.title}</Link>
            <p className="mt-0.5 text-[13px] tabular-nums text-ink-2">
              Rank {e.predicted_rank != null ? Math.round(e.predicted_rank) : "TBD"} · ratio {ratioText(e.watch_ratio_5s)} · {countText(e.views)} views
            </p>
            <p className="mt-0.5 text-xs text-ink-3">
              {RETENTION_LABEL[e.retention_status]}
              {!e.pre_registered && " · predicted after posting, not counted"}
            </p>
          </div>
          <Button size="sm" variant="ghost" aria-label={`Unlink ${e.title}`} disabled={busy} onClick={() => onUnlink(e.id)}>
            <Trash2 className="size-4" aria-hidden="true" />
          </Button>
        </li>
      ))}
    </ul>
  );
}

function OutlierList({ label, items }: { label: string; items: { entry_id: string; title: string; watch_ratio_5s: number }[] }) {
  return (
    <div className="mt-3">
      <h3 className="text-[13px] font-semibold text-ink-2">{label}</h3>
      <ul className="mt-1.5 grid gap-1">
        {items.map((o) => (
          <li key={o.entry_id} className="flex items-baseline justify-between gap-3 text-[14px]">
            <span className="min-w-0 truncate text-ink">{o.title}</span>
            <span className="shrink-0 tabular-nums text-ink-2">{o.watch_ratio_5s.toFixed(2)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
