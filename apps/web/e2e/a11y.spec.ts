import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

/**
 * Accessibility pass (M14): axe-core against WCAG 2.2 A and AA rules on every screen, at desktop
 * and phone widths, plus keyboard checks. Needs the API (port 8000) and this app running; CI runs
 * it in the a11y job (.github/workflows/ci.yml). The landing page carries a full sample report,
 * so the timeline, evidence chips and score card are checked without a worker.
 */

const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];
const PUBLIC = ["/", "/login", "/signup", "/science", "/no-such-page"];
const SIGNED_IN = ["/upload", "/videos", "/script", "/voice", "/arena", "/ledger", "/settings", "/api-keys"];
const WIDTHS = [
  [1440, 900],
  [390, 844],
] as const;

async function audit(page: Page, url: string): Promise<string[]> {
  const found: string[] = [];
  for (const [width, height] of WIDTHS) {
    await page.setViewportSize({ width, height });
    await page.goto(url);
    await page.waitForLoadState("networkidle");
    const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze();
    for (const v of violations) {
      const where = v.nodes.map((n) => n.target.join(" ")).slice(0, 3).join(" | ");
      found.push(`${url} @${width}: ${v.id} (${v.impact}) ${v.help}: ${where}`);
    }
  }
  return found;
}

test("public screens have no axe violations", async ({ page }) => {
  const found: string[] = [];
  for (const url of PUBLIC) found.push(...(await audit(page, url)));
  expect(found, found.join("\n")).toEqual([]);
});

test("signed-in screens have no axe violations", async ({ page }) => {
  await page.goto("/signup?next=/upload");
  await page.getByLabel("Email").fill(`a11y-${Date.now()}@example.test`);
  await page.getByLabel("Password").fill("a11y-test-password-1");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/upload$/);
  const found: string[] = [];
  for (const url of SIGNED_IN) found.push(...(await audit(page, url)));
  expect(found, found.join("\n")).toEqual([]);
});

test("the first Tab reaches the skip link and it moves focus to the content", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Tab");
  const skip = page.getByRole("link", { name: "Skip to content" });
  await expect(skip).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/#/);
});

test("every interactive element on the landing page shows a focus outline", async ({ page }) => {
  await page.goto("/");
  const missing: string[] = [];
  for (let i = 0; i < 25; i += 1) {
    await page.keyboard.press("Tab");
    const info = await page.evaluate(() => {
      const el = document.activeElement as HTMLElement | null;
      if (!el || el === document.body) return null;
      const style = getComputedStyle(el);
      const visible = style.outlineStyle !== "none" && parseFloat(style.outlineWidth) > 0;
      return { name: `${el.tagName.toLowerCase()} ${el.textContent?.trim().slice(0, 30) ?? ""}`, visible };
    });
    if (info === null) break;
    if (!info.visible) missing.push(info.name);
  }
  expect(missing, missing.join("\n")).toEqual([]);
});
