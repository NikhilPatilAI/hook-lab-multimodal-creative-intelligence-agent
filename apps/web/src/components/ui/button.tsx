import { cva, type VariantProps } from "class-variance-authority";
import type { ComponentProps } from "react";

import { cn } from "@/lib/cn";

const base = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-full font-semibold transition-[transform,background-color,box-shadow,color] duration-200 ease-[var(--ease-out-expo)] disabled:pointer-events-none disabled:opacity-50 active:translate-y-px cursor-pointer",
  {
    variants: {
      variant: {
        primary:
          "bg-accent text-white shadow-[inset_0_1px_0_rgb(255_255_255/0.3),0_12px_28px_-10px_rgb(59_76_255/0.75)] hover:bg-accent-deep hover:-translate-y-0.5 hover:shadow-[inset_0_1px_0_rgb(255_255_255/0.3),0_18px_36px_-12px_rgb(59_76_255/0.8)]",
        glass: "glass text-ink hover:bg-white/75 hover:-translate-y-0.5",
        ink: "bg-ink text-white hover:bg-[#23254d] hover:-translate-y-0.5 shadow-[0_10px_24px_-12px_rgb(14_15_44/0.7)]",
        ghost: "text-ink-2 hover:bg-white/55 hover:text-ink",
      },
      size: {
        sm: "h-9 px-4 text-sm",
        md: "h-11 px-5 text-[15px]",
        lg: "h-13 px-7 text-base",
      },
    },
    defaultVariants: { variant: "primary", size: "md" },
  },
);

/** cva joins classes; tailwind-merge then settles clashes such as inline-flex vs a caller's hidden. */
export function buttonVariants(props?: Parameters<typeof base>[0]): string {
  return cn(base(props));
}

export type ButtonProps = ComponentProps<"button"> & VariantProps<typeof base>;

export function Button({ className, variant, size, ...props }: ButtonProps) {
  return <button className={cn(buttonVariants({ variant, size }), className)} {...props} />;
}
