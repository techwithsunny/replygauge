import { expect, test } from "@playwright/test";

const traceSteps = [
  "Load Fixture",
  "Validate Fixture",
  "Assign Deterministic Split",
  "Load Baseline Taxonomy",
  "Score Workflow Candidate",
  "Aggregate Baseline Metrics",
  "Generate Report Data",
] as const;

test("runs the synthetic sample from CTA through progress to an inspectable report", async ({
  page,
}, testInfo) => {
  await page.goto("/");

  await page
    .getByLabel("Get started")
    .getByRole("link", { name: /try sample data/i })
    .click();
  await expect(page.getByRole("heading", { name: "Evaluating the sample fixture." })).toBeVisible();

  await expect(
    page.getByRole("heading", {
      name: /sample tickets are candidates for deflection/i,
    }),
  ).toBeVisible();
  const reviewRegister = page.getByRole("complementary", { name: "Mandatory review register" });
  await expect(reviewRegister).toBeVisible();
  await expect(
    reviewRegister.getByText("Suspected security issues", { exact: true }),
  ).toBeVisible();
  await expect(
    reviewRegister.getByText("Cancellation and refund requests", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "The trade-off, with the claim type attached." }),
  ).toBeVisible();

  await page.getByText("Inspect trace", { exact: true }).click();
  for (const step of traceSteps) {
    await expect(page.getByText(step, { exact: true })).toBeVisible();
  }

  const screenshot = await page.screenshot({ animations: "disabled", fullPage: true });
  await testInfo.attach(`sample-report-${testInfo.project.name}`, {
    body: screenshot,
    contentType: "image/png",
  });
});
