import type { Metadata, Viewport } from "next";
import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";
import Link from "next/link";

import { SiteHeader } from "@/components/site-header";
import { unbounded } from "@/fonts";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Hook Lab: know if your hook holds before you post", template: "%s · Hook Lab" },
  description:
    "Upload a Reel or Short and see, half second by half second, where the first 5 seconds go quiet. Every finding comes with its timestamp.",
};

export const viewport: Viewport = { themeColor: "#eef0ff", width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${GeistSans.variable} ${GeistMono.variable} ${unbounded.variable}`}>
      <body>
        <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-full focus:bg-ink focus:px-4 focus:py-2 focus:text-white">
          Skip to content
        </a>
        <div className="aurora" aria-hidden="true"><i /><i /><i /></div>
        <SiteHeader />
        <main id="main">{children}</main>
        <footer className="mx-auto mt-24 flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 pb-12 text-sm text-ink-3">
          <span>© Hook Lab. Predicted, never guaranteed.</span>
          <nav aria-label="Footer" className="flex gap-5">
            <Link className="hover:text-ink" href="/science">Science</Link>
            <Link className="hover:text-ink" href="/#how">How it works</Link>
          </nav>
        </footer>
      </body>
    </html>
  );
}
