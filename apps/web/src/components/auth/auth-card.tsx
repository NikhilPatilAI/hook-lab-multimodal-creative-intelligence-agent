export function AuthCard({ title, lede, children }: { title: string; lede: string; children: React.ReactNode }) {
  return (
    <div className="mx-auto mt-14 w-full max-w-md px-4 sm:mt-20">
      <div className="glass-strong rounded-[2rem] p-7 sm:p-9">
        <h1 className="text-3xl font-bold tracking-[-0.035em]">{title}</h1>
        <p className="mt-2 text-[15px] leading-relaxed text-ink-2">{lede}</p>
        <div className="mt-7">{children}</div>
      </div>
    </div>
  );
}
