/**
 * Meta's Reels safe area (14% top, 35% bottom, 6% each side), the zone Hook Lab checks text
 * against. Outside it, the app's own buttons and captions may cover text.
 */
export const SAFE = { top: 0.14, bottom: 0.35, side: 0.06 } as const;

export function SafeArea() {
  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-0">
      <div
        className="absolute rounded-md border-[1.5px] border-dashed border-white/70 shadow-[0_0_0_9999px_rgb(217_45_67/0.09)]"
        style={{ top: `${SAFE.top * 100}%`, bottom: `${SAFE.bottom * 100}%`, left: `${SAFE.side * 100}%`, right: `${SAFE.side * 100}%` }}
      >
        <span className="absolute -top-6 left-0 rounded-full bg-black/55 px-2 py-0.5 text-[12px] font-semibold text-white">Safe area for text</span>
      </div>
    </div>
  );
}
