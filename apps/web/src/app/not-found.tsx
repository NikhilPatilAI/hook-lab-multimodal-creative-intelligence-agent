import Link from "next/link";

import { buttonVariants } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="mx-auto mt-24 max-w-md px-4 text-center">
      <div className="glass-strong rounded-[2rem] p-10">
        <h1 className="text-3xl font-bold tracking-[-0.035em]">Nothing here</h1>
        <p className="mt-2 text-[15px] text-ink-2">This page doesn&apos;t exist, or it belongs to another workspace.</p>
        <Link className={buttonVariants({ className: "mt-6" })} href="/">Back to Hook Lab</Link>
      </div>
    </div>
  );
}
