"use client";

import { Loader2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import type { PublicPoll } from "@/lib/api/types";
import { publicArena, voterId } from "@/lib/arena";

function storage(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

export function VoteBooth({ token }: { token: string }) {
  const voter = useRef<string | null>(null);
  const [poll, setPoll] = useState<PublicPoll | null>(null);
  const [count, setCount] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const id = voterId(storage());
    voter.current = id;
    publicArena
      .poll(token, id)
      .then(setPoll)
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "This poll could not be loaded."));
  }, [token]);

  async function choose(winner: number | null) {
    if (!poll?.pair || !voter.current) return;
    setBusy(true);
    setError(null);
    try {
      setPoll(await publicArena.vote(token, voter.current, poll.pair.left, poll.pair.right, winner));
      setCount((c) => c + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "That vote did not go through.");
    } finally {
      setBusy(false);
    }
  }

  if (error && !poll) return <p className="mt-6 rounded-2xl bg-dead-soft px-3 py-2 text-sm text-dead" role="alert">{error}</p>;
  if (!poll) return <Loader2 className="mt-8 size-5 motion-safe:animate-spin text-ink-3" aria-label="Loading" />;
  if (!poll.open) return <p className="mt-6 text-[15px] text-ink-2">Voting on this poll has closed. Thank you.</p>;
  if (!poll.pair) {
    return (
      <p className="mt-6 rounded-2xl bg-live-soft px-3 py-2 text-[15px] text-live" role="status">
        {count > 0 ? "That's every pair. Thank you for voting." : "You have already voted on every pair. Thank you."}
      </p>
    );
  }

  const sides = [poll.pair.left, poll.pair.right];
  return (
    <div className="mt-6">
      <div className="grid grid-cols-2 gap-3">
        {sides.map((index, n) => {
          const item = poll.items[index];
          if (!item) return null;
          return (
            <figure key={`${poll.pair?.left}-${poll.pair?.right}-${index}`} className="min-w-0">
              {item.kind === "video" ? (
                <video
                  src={publicArena.mediaUrl(token, index)}
                  controls
                  playsInline
                  preload="metadata"
                  className="aspect-[9/16] w-full rounded-2xl bg-ink object-contain"
                />
              ) : (
                <blockquote className="glass-strong flex min-h-40 items-center rounded-2xl p-4 text-[17px] font-medium leading-snug text-ink">
                  {item.text}
                </blockquote>
              )}
              <Button className="mt-2 w-full" variant="ink" disabled={busy} onClick={() => void choose(index)}>
                Keep watching {n === 0 ? "A" : "B"}
              </Button>
            </figure>
          );
        })}
      </div>
      <Button className="mt-3 w-full" variant="ghost" disabled={busy} onClick={() => void choose(null)}>
        Can&apos;t decide, skip
      </Button>
      {error && <p className="mt-2 text-sm text-dead" role="alert">{error}</p>}
    </div>
  );
}
