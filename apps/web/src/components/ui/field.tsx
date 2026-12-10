import type { ComponentProps } from "react";

import { cn } from "@/lib/cn";

export function Label({ className, ...props }: ComponentProps<"label">) {
  return <label className={cn("text-sm font-semibold text-ink", className)} {...props} />;
}

export function Input({ className, ...props }: ComponentProps<"input">) {
  return (
    <input
      className={cn(
        "h-12 w-full rounded-2xl border border-white/80 bg-white/70 px-4 text-[15px] text-ink shadow-[inset_0_1px_2px_rgb(14_15_44/0.06)] placeholder:text-ink-3 transition-colors focus:border-accent focus:bg-white focus:outline-none focus-visible:outline-none focus:ring-4 focus:ring-accent/15",
        className,
      )}
      {...props}
    />
  );
}
