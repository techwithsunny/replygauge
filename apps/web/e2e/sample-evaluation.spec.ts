import { expect, test } from "@playwright/test";
import { readFile } from "node:fs/promises";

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
    .getByRole("region", { name: "Cookie choices" })
    .getByRole("button", { name: "Allow anonymous usage" })
    .click();

  await page
    .getByLabel("Get started")
    .getByRole("link", { name: /run built-in sample/i })
    .click();

  await expect(
    page.getByRole("heading", {
      name: /sample tickets are candidates for deflection/i,
    }),
  ).toBeVisible();
  const storyGuide = page.getByRole("navigation", { name: "See the decision in three moments." });
  await expect(storyGuide).toBeVisible();
  await expect(storyGuide.getByRole("link", { name: /discover repetition/i })).toHaveAttribute(
    "href",
    "#moment-repetition",
  );
  await expect(storyGuide.getByRole("link", { name: /reject unsafe automation/i })).toHaveAttribute(
    "href",
    "#moment-rejection",
  );
  await expect(
    storyGuide.getByRole("link", { name: /measure the safe candidate/i }),
  ).toHaveAttribute("href", "#moment-measurement");
  await expect(
    page.getByRole("heading", { name: "Moment one: Repetition becomes visible." }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Moment two: Volume is not permission." }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Moment three: A safe candidate earns a bounded pilot." }),
  ).toBeVisible();
  const rejectedDecision = page.getByRole("article", { name: "Password and access issues" });
  await expect(
    rejectedDecision.getByText("Auto-resolution rejected", { exact: true }),
  ).toBeVisible();
  await expect(rejectedDecision.getByText("72 recurring tickets", { exact: true })).toBeVisible();
  await expect(
    rejectedDecision.getByText("Account Ownership · Identity", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Product how-to earned the candidate lane." }),
  ).toBeVisible();
  const reviewRegister = page.getByRole("complementary", { name: "Mandatory review register" });
  await expect(reviewRegister).toBeVisible();
  await expect(
    reviewRegister.getByText("Suspected security issues", { exact: true }),
  ).toBeVisible();
  await expect(
    reviewRegister.getByText("Cancellation and refund requests", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText("Projected deflection", { exact: true })).toBeVisible();

  await page.getByText("Inspect trace", { exact: true }).click();
  for (const step of traceSteps) {
    await expect(page.getByText(step, { exact: true })).toBeVisible();
  }

  await expect(page.getByRole("heading", { name: /optional implementation files/i })).toBeVisible();
  await page.getByText("Open optional technical exports", { exact: true }).click();
  const briefRow = page.getByRole("article").filter({ hasText: "Implementation brief" });
  await briefRow.getByRole("button", { name: "Prepare file" }).click();
  await expect(briefRow.getByText("Ready to download")).toBeVisible();
  await expect(
    briefRow.getByText("The technical contents stay out of the product screen.", { exact: false }),
  ).toBeVisible();
  await expect(page.locator("pre")).toHaveCount(0);

  const briefDownloadEvent = page.waitForEvent("download");
  await briefRow.getByRole("button", { name: "Download Implementation brief" }).click();
  const briefDownload = await briefDownloadEvent;
  expect(briefDownload.suggestedFilename()).toMatch(
    /^replygauge-implementation-brief-[a-f0-9-]+\.md$/,
  );
  const briefPath = await briefDownload.path();
  expect(briefPath).not.toBeNull();
  expect(await readFile(briefPath!, "utf8")).toContain("# ReplyGauge implementation brief");

  const n8nRow = page.getByRole("article").filter({ hasText: "n8n pilot template" });
  await n8nRow.getByRole("button", { name: "Prepare file" }).click();
  await expect(n8nRow.getByText("Ready to download")).toBeVisible();
  const n8nDownloadEvent = page.waitForEvent("download");
  await n8nRow.getByRole("button", { name: "Download n8n pilot template" }).click();
  const n8nDownload = await n8nDownloadEvent;
  expect(n8nDownload.suggestedFilename()).toMatch(/^replygauge-n8n-template-[a-f0-9-]+\.json$/);
  const n8nPath = await n8nDownload.path();
  expect(n8nPath).not.toBeNull();
  const n8nWorkflow = JSON.parse(await readFile(n8nPath!, "utf8")) as {
    readonly active: boolean;
    readonly nodes: readonly { readonly name: string; readonly type: string }[];
  };
  expect(n8nWorkflow.active).toBe(false);
  expect(n8nWorkflow.nodes[0]).toMatchObject({
    name: "Manual Trigger",
    type: "n8n-nodes-base.manualTrigger",
  });

  const usefulness = page.getByRole("region", {
    name: "Did this report change what you would automate?",
  });
  await usefulness.getByRole("button", { name: "Partly" }).click();
  await expect(
    usefulness.getByText("Rating recorded. No ticket content or identity was included."),
  ).toBeVisible();

  await page.evaluate(() => {
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
    document.querySelector<HTMLElement>(".skip-link")?.setAttribute("hidden", "");
    window.scrollTo(0, 0);
  });

  const screenshot = await page.screenshot({ animations: "disabled", fullPage: true });
  await testInfo.attach(`sample-report-${testInfo.project.name}`, {
    body: screenshot,
    contentType: "image/png",
  });
});
