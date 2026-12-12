import type { Metadata } from "next";

import { VoteBooth } from "@/components/arena/vote-booth";

type Params = { params: Promise<{ token: string }> };

export const metadata: Metadata = {
  title: "Which would you keep watching?",
  description: "A blind Hook Arena poll. Pick the opening you would keep watching.",
  // Poll links are capabilities: keep them out of search indexes.
  robots: { index: false, follow: false },
};

/** The public, blind vote page: two openings at a time, no labels, no scores, no sign in. */
export default async function VotePage({ params }: Params) {
  const { token } = await params;
  return (
    <div className="mx-auto mt-10 max-w-2xl px-4 sm:mt-14">
      <h1 className="text-[clamp(1.75rem,5vw,2.5rem)] font-bold leading-[1.1] tracking-[-0.03em]">Which would you keep watching?</h1>
      <p className="mt-2 text-[15px] text-ink-2">Pick the opening that makes you want to see more. There are no right answers.</p>
      <VoteBooth token={token} />
    </div>
  );
}
