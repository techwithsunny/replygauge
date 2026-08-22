import { expect, test } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { expectNoAutomatedA11yViolations } from "./accessibility";
import { measureReflow } from "./reflow";
import { createVerifiedAccount } from "./verified-account";

const repositoryRoot = fileURLToPath(new URL("../../..", import.meta.url));

test("uploads and validates the synthetic fixture through private storage", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);

  const email = `synthetic-upload-${testInfo.project.name}-${Date.now()}@example.test`;

  await page.goto("/sign-in");
  await createVerifiedAccount(page, {
    email,
    name: "Synthetic Upload Owner",
    password: "ReplyGauge-test-only-2026!",
  });

  await page.getByRole("link", { name: "Upload a synthetic CSV" }).click();
  await expect(
    page.getByRole("heading", { name: "Upload and inspect your CSV before analysis." }),
  ).toBeVisible();
  await expectNoAutomatedA11yViolations(page);
  await page
    .getByLabel("Choose CSV file")
    .setInputFiles(path.join(repositoryRoot, "fixtures/synthetic/v1/tickets.csv"));
  await page.getByRole("button", { name: "Upload and validate" }).click();

  await expect(page.getByRole("heading", { name: "Structure accepted" })).toBeVisible();
  await expect(page.getByText("300", { exact: true })).toBeVisible();
  await expect(
    page.getByText(/Analysis remains locked until privacy controls are complete/),
  ).toBeVisible();
  await expect(page.getByRole("heading", { name: "Canonical column mapping" })).toBeVisible();

  await page.getByRole("button", { name: "Scan and redact" }).click();
  await expect(page.getByRole("heading", { name: "Redaction review required" })).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.getByText(/cannot guarantee that all sensitive data was found/i)).toBeVisible();
  await expect(page.getByText("email", { exact: true })).toBeVisible();
  await expect(page.getByText(/Analysis remains locked until approval is recorded/)).toBeVisible();
  await expectNoAutomatedA11yViolations(page);

  await page.getByLabel("I reviewed the canonical column mapping.").check();
  await page.getByLabel("I reviewed the redacted examples and aggregate counts.").check();
  await page.getByLabel("I understand automated detection may miss sensitive data.").check();
  await page.getByRole("button", { name: "Approve privacy review" }).click();
  await expect(page.getByRole("heading", { name: "Privacy approval recorded" })).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.getByText(/raw upload has already been deleted/)).toBeVisible();

  await page.getByRole("button", { name: "Discover categories" }).click();
  await expect(page.getByRole("heading", { name: "Automation opportunity explorer" })).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.getByText(/train tickets only/).first()).toBeVisible();
  await expect(page.getByText(/Password Access Issue/).first()).toBeVisible();

  await page.getByRole("button", { name: "Score and recommend" }).click();
  await expect(page.getByRole("heading", { name: "Recommended treatment" })).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.getByText("Reasons against", { exact: true })).toBeVisible();
  await expect(page.getByText(/Held-out evaluation is still required/).first()).toBeVisible();
  await page.getByText("Inspect weighted score explanation", { exact: true }).click();
  await expect(page.locator(".score-table-wrap").getByRole("table")).toBeVisible();
  await expect(page.getByText(/train share \/ configured full-score share/).first()).toBeVisible();

  await page.getByRole("button", { name: "Test one held-out ticket" }).click();
  await expect(
    page.getByRole("heading", { name: /Insufficient evidence to draft|Human review required/ }),
  ).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText("No draft was presented as an answer.")).toBeVisible();
  await expect(page.getByText(/policy inputs, not model probabilities/i)).toBeVisible();

  await page.getByRole("button", { name: "Run held-out evaluation" }).click();
  await expect(page.getByRole("heading", { name: "Candidate evidence under load" })).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.getByRole("heading", { name: "Quality versus coverage" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Confusion view" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Recorded candidate economics" })).toBeVisible();
  await expect(page.getByText(/not actual deflection/i).first()).toBeVisible();
  const privateReportWidth = await measureReflow(page);
  expect(
    privateReportWidth.scrollWidth,
    `private evaluation overflowed: ${JSON.stringify(privateReportWidth)}`,
  ).toBeLessThanOrEqual(privateReportWidth.viewportWidth + 1);
  await expectNoAutomatedA11yViolations(page);

  const casePages = page.getByRole("navigation", { name: "Held-out ticket pages" });
  await expect(casePages).toContainText(/Showing 1–12 of \d+ evaluated tickets/);
  const nextCases = casePages.getByRole("button", { name: "Next cases" });
  await nextCases.focus();
  await expect(nextCases).toBeFocused();
  await nextCases.press("Enter");
  await expect(casePages.getByText(/Page 2 of \d+/)).toBeVisible();
  const previousCases = casePages.getByRole("button", { name: "Previous cases" });
  await previousCases.focus();
  await expect(previousCases).toBeFocused();
  await previousCases.press("Enter");
  await expect(casePages.getByText(/Page 1 of \d+/)).toBeVisible();

  const developmentToolbar = page.locator("nextjs-portal");
  if ((await developmentToolbar.count()) > 0) {
    await developmentToolbar.evaluate((element) => element.remove());
  }
  await page.locator(".skip-link").evaluate((element) => element.setAttribute("hidden", ""));
  const screenshot = await page.screenshot({ animations: "disabled", fullPage: true });
  await testInfo.attach(`synthetic-upload-${testInfo.project.name}`, {
    body: screenshot,
    contentType: "image/png",
  });

  await page.getByRole("button", { name: "Delete dataset now" }).click();
  await expect(page.getByText(/rolling seven-day restore window expires/)).toBeVisible();
  await page.getByRole("button", { name: "Permanently delete dataset" }).click();
  await expect(page.getByRole("heading", { name: "Primary data deleted" })).toBeVisible();
  await expect(page.getByText(/rolling seven-day restore window expires/)).toBeVisible();
  await expect(page.getByRole("link", { name: "Return to workspace" })).toBeVisible();
});
