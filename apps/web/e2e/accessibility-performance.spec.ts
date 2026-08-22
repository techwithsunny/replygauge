import { expect, test, type Page } from "@playwright/test";

import { expectNoAutomatedA11yViolations } from "./accessibility";
import { measureReflow } from "./reflow";

const publicRoutes = [
  { name: "landing", path: "/" },
  { name: "sample report", path: "/sample?autostart=1" },
  { name: "methodology", path: "/methodology" },
  { name: "privacy", path: "/privacy" },
  { name: "security", path: "/security" },
  { name: "acceptable use", path: "/acceptable-use" },
  { name: "sign in", path: "/sign-in" },
] as const;

const performanceBudgets = {
  landing: { domNodes: 350, firstPartyBytes: 1_500_000 },
  sample: { domNodes: 1_500, firstPartyBytes: 2_500_000 },
} as const;

async function waitForRoute(page: Page, path: string): Promise<void> {
  await page.goto(path, { waitUntil: "networkidle" });
  if (path.startsWith("/sample")) {
    await expect(
      page.getByRole("heading", { name: /sample tickets are candidates for deflection/i }),
    ).toBeVisible();
  }
}

for (const route of publicRoutes) {
  test(`${route.name} has no automated WCAG A or AA violations`, async ({ page }) => {
    await waitForRoute(page, route.path);

    await expectNoAutomatedA11yViolations(page);
  });
}

test("public pages do not overflow at 360px or after 200% text scaling", async ({ page }) => {
  await page.setViewportSize({ height: 800, width: 360 });

  for (const route of publicRoutes) {
    await waitForRoute(page, route.path);

    await page.evaluate(() => {
      document.documentElement.style.fontSize = "";
    });

    const ordinaryWidth = await measureReflow(page);
    expect(
      ordinaryWidth.scrollWidth,
      `${route.name} overflowed at 360px: ${JSON.stringify(ordinaryWidth)}`,
    ).toBeLessThanOrEqual(ordinaryWidth.viewportWidth + 1);

    await page.evaluate(() => {
      document.documentElement.style.fontSize = "200%";
    });
    const scaledWidth = await measureReflow(page);
    expect(
      scaledWidth.scrollWidth,
      `${route.name} overflowed after 200% text scaling: ${JSON.stringify(scaledWidth)}`,
    ).toBeLessThanOrEqual(scaledWidth.viewportWidth + 1);
  }
});

for (const route of [
  { budget: performanceBudgets.landing, name: "landing", path: "/" },
  { budget: performanceBudgets.sample, name: "sample", path: "/sample?autostart=1" },
] as const) {
  test(`${route.name} stays within its transfer and DOM budgets`, async ({ page }) => {
    await waitForRoute(page, route.path);

    const measurements = await page.evaluate(() => {
      const firstPartyBytes = performance
        .getEntriesByType("resource")
        .filter((entry) => entry.name.startsWith(window.location.origin))
        .reduce((total, entry) => total + (entry as PerformanceResourceTiming).transferSize, 0);

      return {
        domNodes: document.getElementsByTagName("*").length,
        firstPartyBytes,
      };
    });

    expect(measurements.domNodes).toBeLessThanOrEqual(route.budget.domNodes);
    expect(measurements.firstPartyBytes).toBeLessThanOrEqual(route.budget.firstPartyBytes);
  });
}

test("keyboard focus reaches the primary sample action with a visible indicator", async ({
  page,
}) => {
  await page.goto("/");

  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to main content" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#main-content")).toBeFocused();

  const primaryAction = page.getByRole("link", { name: /run built-in sample/i }).first();
  await primaryAction.focus();
  await expect(primaryAction).toBeFocused();
  await expect
    .poll(() =>
      primaryAction.evaluate((element) => {
        const styles = getComputedStyle(element);
        return styles.outlineStyle !== "none" && Number.parseFloat(styles.outlineWidth) >= 3;
      }),
    )
    .toBe(true);
});

test("reduced motion removes the repeating loading animation", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await page
    .getByRole("link", { name: /run built-in sample/i })
    .first()
    .click();

  const loadingFill = page.locator(".loading-track > span");
  await expect(loadingFill).toBeVisible();
  await expect
    .poll(() => loadingFill.evaluate((element) => getComputedStyle(element).animationName))
    .toBe("none");
  await expect(
    page.getByRole("heading", { name: /sample tickets are candidates for deflection/i }),
  ).toBeVisible();
});
