import path from "node:path";

import { expect, test } from "@playwright/test";

const FIXTURE = path.resolve(import.meta.dirname, "..", "..", "..", "tests", "fixtures", "generated", "slow_start.mp4");

test("ask Hook Lab, run a diagnosis, then create and revoke an API key", async ({ page }) => {
  await page.goto("/signup?next=/upload");
  await page.getByLabel("Email").fill(`agent-${Date.now()}@example.test`);
  await page.getByLabel("Password").fill("agent-test-password-1");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/upload$/);

  await page.getByTestId("file-input").setInputFiles(FIXTURE);
  await page.waitForURL(/\/reports\/[0-9a-f-]{36}$/, { timeout: 150_000 });
  const reportUrl = page.url();

  // Chat: a suggested question, a cited answer, an honest source line and a trace.
  const ask = page.getByTestId("ask-panel");
  await ask.getByRole("button", { name: "Why do viewers drop off?" }).click();
  const turn = ask.getByTestId("chat-turn").first();
  await expect(turn).toContainText("Why do viewers drop off?");
  await expect(turn.getByText("No language model is connected yet")).toBeVisible();
  await expect(turn.getByTestId("trace-panel")).toBeVisible();

  // An evidence chip in the answer seeks the video.
  const video = page.getByTestId("report-video");
  await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.readyState)).toBeGreaterThan(0);
  await turn.getByRole("button", { name: /3\.0s/ }).first().click();
  await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.currentTime)).toBeGreaterThanOrEqual(2.9);

  // The conversation is kept on the server, so a reload shows it again.
  await page.reload();
  await expect(page.getByTestId("ask-panel").getByTestId("chat-turn")).toHaveCount(1);

  // Diagnosis: claims with chips and no invented score.
  const check = page.getByTestId("deep-check");
  await check.getByRole("button", { name: "Diagnose" }).click();
  const diagnosis = check.getByTestId("diagnosis");
  // With a trained model whose 90% interval is wide, the agent first asks for context.
  const question = check.getByTestId("interrupt-card");
  await expect(diagnosis.or(question)).toBeVisible();
  if (await question.isVisible()) {
    await question.locator("textarea").fill("A cooking reel for college students, posted on Instagram");
    await question.getByRole("button", { name: "Send answer" }).click();
  }
  await expect(diagnosis).toBeVisible();
  await expect(diagnosis).not.toContainText("%");
  await expect(check.getByRole("button", { name: "Run again" })).toBeVisible();

  // API keys: shown once, listed by prefix, revoked.
  await page.goto("/api-keys");
  await page.getByLabel("Name this key").fill("E2E client");
  await page.getByRole("button", { name: "Create key" }).click();
  const fresh = page.getByTestId("new-key");
  await expect(fresh).toContainText("hlk_");
  await expect(fresh).toContainText("mcp-remote");
  await expect(page.getByTestId("api-key")).toHaveCount(1);
  page.once("dialog", (d) => void d.accept());
  await page.getByRole("button", { name: "Revoke E2E client" }).click();
  await expect(page.getByTestId("api-key")).toHaveCount(0);
  await expect(fresh).toBeHidden();

  await page.goto(reportUrl);
  await expect(page.getByTestId("deep-check").getByTestId("diagnosis")).toBeVisible();
});
