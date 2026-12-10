import localFont from "next/font/local";

/** Display face for headings and the wordmark: Unbounded, self-hosted (SIL OFL 1.1, Google Fonts, fetched 2026-12-10). */
export const unbounded = localFont({
  src: [{ path: "./unbounded-latin.woff2" }, { path: "./unbounded-latin-ext.woff2" }],
  weight: "200 900",
  variable: "--font-unbounded",
  display: "swap",
});
