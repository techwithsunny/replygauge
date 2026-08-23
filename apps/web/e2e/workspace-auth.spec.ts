import { expect, test } from "@playwright/test";

import { expectNoAutomatedA11yViolations } from "./accessibility";
import { createVerifiedAccount } from "./verified-account";

test("creates, protects, and reopens a private workspace", async ({ page }, testInfo) => {
  const email = `synthetic-owner-${testInfo.project.name}-${Date.now()}@example.test`;
  const password = "ReplyGauge-test-only-2026!";

  await page.goto("/workspace");
  await expect(page).toHaveURL(/\/sign-in$/);
  await expect(page.getByRole("button", { name: "Continue with Google" })).toBeVisible();

  await createVerifiedAccount(page, {
    email,
    name: "Synthetic Workspace Owner",
    password,
  });

  await expect(page).toHaveURL(/\/workspace$/);
  await expect(page.getByRole("heading", { name: "ReplyGauge workspace" })).toBeVisible();
  await expect(page.getByText("Nothing private has been added yet.")).toBeVisible();
  await expect(page.getByText("Owner", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("Private datasets", { exact: true }).locator("..")).toContainText(
    "0",
  );
  await expect(page.getByText("Evaluation runs", { exact: true }).locator("..")).toContainText("0");
  await expect(page.getByRole("link", { name: "Workspace", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
  await expectNoAutomatedA11yViolations(page);
  const developmentToolbar = page.locator("nextjs-portal");
  if ((await developmentToolbar.count()) > 0) {
    await developmentToolbar.evaluate((element) => element.remove());
  }
  await page.locator(".skip-link").evaluate((element) => element.setAttribute("hidden", ""));
  await page.locator("main").focus();

  const screenshot = await page.screenshot({ animations: "disabled", fullPage: true });
  await testInfo.attach(`private-workspace-${testInfo.project.name}`, {
    body: screenshot,
    contentType: "image/png",
  });

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("link", { name: "Sign in", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Sign up", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Sign out" })).toHaveCount(0);

  await page.goto("/sign-in");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Open workspace" }).click();
  await expect(page).toHaveURL(/\/workspace$/);
  await expect(page.getByRole("heading", { name: "ReplyGauge workspace" })).toBeVisible();
});
