import path from "node:path";

import { expect, test } from "@playwright/test";

/** Opt-in captures of the signed-in screens for design review: HOOKLAB_SHOTS=<dir> npx playwright test screens */
const OUT = process.env.HOOKLAB_SHOTS;
const FIXTURE = path.resolve(import.meta.dirname, "..", "..", "..", "tests", "fixtures", "generated", "slow_start.mp4");

test.skip(!OUT, "Set HOOKLAB_SHOTS to a folder to capture screens.");

test("capture signed-in screens", async ({ page }) => {
  const dir = OUT as string;
  await page.goto("/signup?next=/upload");
  await page.getByLabel("Email").fill(`shots-${Date.now()}@example.test`);
  await page.getByLabel("Password").fill("shots-test-password-1");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/upload$/);
  for (const [w, h] of [[1440, 900], [390, 844]] as const) {
    await page.setViewportSize({ width: w, height: h });
    await page.screenshot({ path: path.join(dir, `upload-${w}.png`), fullPage: true });
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByTestId("file-input").setInputFiles(FIXTURE);
  await expect(page.getByTestId("stages")).toBeVisible({ timeout: 60_000 });
  await page.screenshot({ path: path.join(dir, "progress-1440.png") });
  await page.waitForURL(/\/reports\//, { timeout: 150_000 });
  const report = page.url();
  for (const [w, h] of [[1440, 900], [390, 844]] as const) {
    await page.setViewportSize({ width: w, height: h });
    await page.goto(report);
    await page.screenshot({ path: path.join(dir, `report-${w}.png`), fullPage: true });
    await page.goto("/videos");
    await page.screenshot({ path: path.join(dir, `videos-${w}.png`), fullPage: true });
    await page.goto("/science");
    await page.screenshot({ path: path.join(dir, `science-${w}.png`), fullPage: true });
  }
});
