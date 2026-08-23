import { expect, test } from "@playwright/test";

test("keeps public release documentation readable and connected", async ({ page }, testInfo) => {
  await page.goto("/methodology");

  await expect(
    page.getByRole("heading", { name: "Evidence should remain legible after the score appears." }),
  ).toBeVisible();
  await expect(page.getByRole("navigation", { name: /sections$/ })).toBeVisible();
  await expect(page.getByText("Projected deflection is not actual deflection")).toBeVisible();
  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute(
    "href",
    "https://replygauge.app/methodology",
  );
  await expect(page.locator('meta[property="og:image"]')).toHaveAttribute(
    "content",
    "https://replygauge.app/brand/replygauge-social-card.png",
  );
  await expect(page.locator('link[rel="icon"]')).toHaveCount(1);

  const footerGap = await page
    .getByRole("navigation", { name: "Footer navigation" })
    .evaluate((element) => Number.parseFloat(getComputedStyle(element).columnGap));
  expect(footerGap).toBeGreaterThanOrEqual(testInfo.project.name.startsWith("mobile") ? 12 : 20);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  );

  await page.getByRole("navigation", { name: "Footer navigation" }).getByText("Privacy").click();
  await expect(
    page.getByRole("heading", { name: "Privacy, with deadlines instead of vague promises." }),
  ).toBeVisible();
  await expect(page.getByText("does not claim instant erasure from backups")).toBeVisible();

  await page.getByRole("navigation", { name: "Footer navigation" }).getByText("Security").click();
  await expect(
    page.getByRole("heading", { name: "Security is a chain of boundaries, not a badge." }),
  ).toBeVisible();

  await page
    .getByRole("navigation", { name: "Footer navigation" })
    .getByText("Acceptable use")
    .click();
  await expect(
    page.getByRole("heading", { name: "Use ReplyGauge to evaluate, never to act without review." }),
  ).toBeVisible();

  await page.goto("/methodology");
  const screenshot = await page.screenshot({ animations: "disabled", fullPage: true });
  await testInfo.attach(`public-methodology-${testInfo.project.name}`, {
    body: screenshot,
    contentType: "image/png",
  });
});
