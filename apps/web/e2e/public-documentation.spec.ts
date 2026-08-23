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

  const footerLayout = await page
    .getByRole("navigation", { name: "Footer navigation" })
    .evaluate((element) => {
      const style = getComputedStyle(element);
      const links = Array.from(element.children).map((child) => child.getBoundingClientRect());
      const [firstLink, secondLink] = links;

      return {
        columnGap: Number.parseFloat(style.columnGap),
        display: style.display,
        firstRowGap: firstLink && secondLink ? secondLink.left - firstLink.right : null,
        gridTemplateColumns: style.gridTemplateColumns,
        itemLefts: links.map((link) => Math.round(link.left)),
        rowGap: Number.parseFloat(style.rowGap),
      };
    });

  expect(footerLayout.display).toBe("grid");
  if (testInfo.project.name.startsWith("mobile")) {
    expect(footerLayout.gridTemplateColumns.split(" ")).toHaveLength(1);
    expect(new Set(footerLayout.itemLefts).size).toBe(1);
    expect(footerLayout.rowGap).toBeGreaterThanOrEqual(12);
  } else {
    expect(footerLayout.gridTemplateColumns.split(" ")).toHaveLength(2);
    expect(footerLayout.columnGap).toBeGreaterThanOrEqual(32);
    expect(footerLayout.firstRowGap).toBeGreaterThanOrEqual(32);
  }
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
