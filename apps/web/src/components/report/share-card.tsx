"use client";

import { Check, Copy, Link2, Loader2 } from "lucide-react";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import type { ShareLink } from "@/lib/api/types";
import { shareApi } from "@/lib/share";

const when = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short" });

/**
 * Make a public link to this report's score and key moments. The link never shows the video,
 * its filename, words or on-screen text. Hook Lab keeps only a hash, so the URL is shown once.
 */
export function ShareCard({ reportId }: { reportId: string }) {
  const [links, setLinks] = useState<ShareLink[]>([]);
  const [fresh, setFresh] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    shareApi.list(reportId).then((all) => live && setLinks(all)).catch(() => undefined);
    return () => {
      live = false;
    };
  }, [reportId]);

  async function create() {
    setBusy("create");
    setError(null);
    try {
      const made = await shareApi.create(reportId);
      setFresh(`${window.location.origin}${made.path}`);
      setLinks((all) => [made, ...all]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not make a link. Try again.");
    } finally {
      setBusy(null);
    }
  }

  async function revoke(link: ShareLink) {
    setBusy(link.id);
    setError(null);
    try {
      await shareApi.revoke(link.id);
      setLinks((all) => all.map((l) => (l.id === link.id ? { ...l, revoked_at: new Date().toISOString() } : l)));
      setFresh(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not turn the link off. Try again.");
    } finally {
      setBusy(null);
    }
  }

  async function copy(text: string) {
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  }

  const active = links.filter((l) => !l.revoked_at);
  return (
    <section aria-labelledby="sh-h" className="glass rounded-[var(--radius-glass)] p-4 sm:p-5" data-testid="share">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 id="sh-h" className="text-base font-semibold tracking-[-0.01em]">Share</h3>
          <p className="mt-1 text-[13px] leading-snug text-ink-3">
            A public page with your score, its interval and the key moments, plus a card for Stories. No video, filename or words.
          </p>
        </div>
        <Button size="sm" variant="glass" disabled={busy !== null} onClick={() => void create()}>
          {busy === "create" ? <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" /> : <Link2 className="size-4" aria-hidden="true" />}
          Make a link
        </Button>
      </div>
      {fresh && (
        <div className="mt-4 rounded-2xl border border-accent/25 bg-accent-soft/70 p-3" data-testid="share-url">
          <p className="text-[13px] font-semibold">Copy it now: Hook Lab keeps only a hash, so it is shown once.</p>
          <div className="mt-2 flex items-center gap-2">
            <code className="min-w-0 flex-1 truncate rounded-xl bg-white/80 px-3 py-2 font-mono text-[13px]">{fresh}</code>
            <Button size="sm" variant="ghost" onClick={() => void copy(fresh)} aria-label="Copy link">
              {copied ? <Check className="size-4" aria-hidden="true" /> : <Copy className="size-4" aria-hidden="true" />}
              {copied ? "Copied" : "Copy"}
            </Button>
          </div>
          <a className="mt-2 inline-block text-[13px] font-semibold text-accent hover:text-accent-deep" href={`${fresh}/story`} target="_blank" rel="noreferrer">
            Open the Stories card (1080 × 1920)
          </a>
        </div>
      )}
      {active.length > 0 && (
        <ul className="mt-3 divide-y divide-ink/[0.07]">
          {active.map((link) => (
            <li key={link.id} className="flex items-center justify-between gap-3 py-2.5 text-[13px]">
              <span className="text-ink-2">Link made {when.format(new Date(link.created_at))}</span>
              <Button size="sm" variant="ghost" disabled={busy !== null} onClick={() => void revoke(link)}>
                {busy === link.id && <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" />}
                Turn off
              </Button>
            </li>
          ))}
        </ul>
      )}
      {error && <p role="alert" className="mt-3 text-[13px] font-medium text-dead">{error}</p>}
    </section>
  );
}
