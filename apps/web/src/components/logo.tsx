import Link from "next/link";

export function Logo() {
  return (
    <Link href="/" className="flex shrink-0 items-center gap-2.5 whitespace-nowrap font-display text-[17px] font-bold tracking-[-0.02em] text-ink">
      <span aria-hidden="true" className="grid size-8 place-items-center rounded-[10px] bg-accent shadow-[inset_0_1px_0_rgb(255_255_255/0.35),0_8px_18px_-8px_rgb(59_76_255/0.8)]">
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
          <path d="M5 2.5v6.2a3.3 3.3 0 1 0 6.6 0V7.5" stroke="#fff" strokeWidth="2.1" strokeLinecap="round" />
          <path d="M9.6 9.4 11.6 7.5l2 1.9" stroke="#fff" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </span>
      Hook Lab
    </Link>
  );
}
