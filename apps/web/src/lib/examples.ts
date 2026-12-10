/** Labels for the "videos that held viewers" card. */

export type Match = "both" | "meaning" | "words";

/** The decile band of a library percentile: 91 is "Top 10%", 65 is "Top 40%" (never rounded up). */
export function percentileBand(percentile: number): string {
  const decile = Math.min(9, Math.floor(percentile / 10));
  return `Top ${100 - decile * 10}% of the library`;
}

export function matchLabel(match: Match): string {
  if (match === "both") return "Same words and meaning";
  if (match === "meaning") return "Similar meaning";
  return "Shared words";
}
