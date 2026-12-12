import { defineConfig } from "@playwright/test";

/**
 * Smoke test against the real stack: the API (port 8000), a worker and this app (port 3000)
 * must already be running. Uses the Edge that ships with Windows, so no browser download.
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 180_000,
  expect: { timeout: 15_000 },
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: process.env.HOOKLAB_WEB_URL ?? "http://127.0.0.1:3000",
    // Locally the Edge that ships with Windows; in CI the Chromium Playwright installs.
    channel: process.env.CI ? undefined : (process.env.PLAYWRIGHT_CHANNEL ?? "msedge"),
    trace: "retain-on-failure",
  },
});
