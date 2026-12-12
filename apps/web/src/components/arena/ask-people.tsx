"use client";

import { Check, Copy, Loader2, Users } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import type { PollCreated } from "@/lib/api/types";
import { arenaApi } from "@/lib/arena";

/** Turn a Surgeon or Script Doctor run into a blind Hook Arena poll and show its link once. */
export function AskPeople({ kind, runId }: { kind: "surgeon" | "script"; runId: string }) {
  const [poll, setPoll] = useState<PollCreated | null>(null);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function create() {
    setBusy(true);
    setError(null);
    try {
      setPoll(await arenaApi.create(kind, runId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not make the poll. Try again.");
    } finally {
      setBusy(false);
    }
  }

  const url = poll ? `${typeof window === "undefined" ? "" : window.location.origin}${poll.path}` : "";

  return (
    <div className="mt-5 rounded-2xl border border-white/60 bg-white/40 p-3 sm:p-4" data-testid="ask-people">
      <p className="text-sm font-semibold text-ink">Ask people, not just the model</p>
      <p className="mt-1 text-[13px] leading-relaxed text-ink-2">
        Hook Arena shows viewers two {kind === "surgeon" ? "openings" : "hooks"} at a time, blind, and counts which they would keep watching.
        Votes check the model; they never change its score.
      </p>
      {!poll ? (
        <Button className="mt-3" size="sm" variant="glass" disabled={busy} onClick={() => void create()}>
          {busy ? <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" /> : <Users className="size-4" aria-hidden="true" />}
          Make a voting link
        </Button>
      ) : (
        <div className="mt-3 grid gap-2">
          <div className="flex min-w-0 items-center gap-2">
            <code className="min-w-0 flex-1 truncate rounded-xl bg-white/70 px-3 py-2 text-[13px]">{url}</code>
            <Button
              size="sm"
              variant="ink"
              aria-label="Copy the voting link"
              onClick={() => {
                void navigator.clipboard?.writeText(url).then(() => setCopied(true));
              }}
            >
              {copied ? <Check className="size-4" aria-hidden="true" /> : <Copy className="size-4" aria-hidden="true" />}
              {copied ? "Copied" : "Copy"}
            </Button>
          </div>
          <p className="text-xs text-ink-3">
            Hook Lab shows this link once and keeps only its hash. Results build up in{" "}
            <Link href="/arena" className="font-semibold text-accent hover:text-accent-deep">Hook Arena</Link>.
          </p>
        </div>
      )}
      {error && <p className="mt-2 text-sm text-dead" role="alert">{error}</p>}
    </div>
  );
}
