import { expect, test } from "@playwright/test";

test("keeps optional usage measurement off until the visitor chooses it", async ({ page }) => {
  await page.goto("/");

  const choices = page.getByRole("region", { name: "Cookie choices" });
  await expect(choices).toBeVisible();
  await expect(choices).toContainText("never ticket text, file names, prompts, replies");

  await choices.getByRole("button", { name: "Essential only" }).click();
  await expect(choices).toBeHidden();
  await expect
    .poll(() => page.evaluate(() => document.cookie))
    .toContain("replygauge_consent=essential");

  await page.getByRole("button", { name: "Cookie settings" }).click();
  await expect(choices).toBeVisible();
  await choices.getByRole("button", { name: "Allow anonymous usage" }).click();
  await expect(choices).toBeHidden();
  await expect
    .poll(() => page.evaluate(() => document.cookie))
    .toContain("replygauge_consent=analytics");

  await page.reload();
  await expect(choices).toBeHidden();
});
