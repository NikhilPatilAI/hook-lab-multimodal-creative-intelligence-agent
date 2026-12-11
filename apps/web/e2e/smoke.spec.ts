import path from "node:path";

import { expect, test } from "@playwright/test";

const FIXTURE = path.resolve(import.meta.dirname, "..", "..", "..", "tests", "fixtures", "generated", "slow_start.mp4");

test("sign up, upload, watch progress, open the report and seek from a finding", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Know if your hook holds");

  await page.goto("/signup?next=/upload");
  await page.getByLabel("Email").fill(`smoke-${Date.now()}@example.test`);
  await page.getByLabel("Password").fill("smoke-test-password-1");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/upload$/);

  await page.getByTestId("file-input").setInputFiles(FIXTURE);
  await expect(page.getByTestId("stages")).toBeVisible({ timeout: 60_000 });
  await expect(page.locator('[data-stage="validate"][data-state="done"], [data-stage="validate"][data-state="cached"]')).toBeVisible({ timeout: 60_000 });

  await page.waitForURL(/\/reports\/[0-9a-f-]{36}$/, { timeout: 150_000 });
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("slow_start.mp4");
  // With a trained model on the server the card shows the Hook Rank, without one it says so.
  await expect(page.getByText("Hook Score not available yet").or(page.getByRole("heading", { name: "Hook Rank" }))).toBeVisible();

  const video = page.getByTestId("report-video");
  await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.readyState)).toBeGreaterThan(0);

  const finding = page.getByRole("button", { name: /First word at 3\.0s/ });
  await finding.click();
  await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.currentTime)).toBeGreaterThanOrEqual(2.9);

  await page.goto("/videos");
  await expect(page.getByRole("link", { name: /slow_start\.mp4/ })).toBeVisible();
});
