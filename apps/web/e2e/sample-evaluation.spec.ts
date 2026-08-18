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
    .getByLabel("Get started")
    .getByRole("link", { name: /try sample data/i })
    .click();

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

  await expect(page.getByRole("heading", { name: /take the evidence forward/i })).toBeVisible();
  const briefRow = page.getByRole("article").filter({ hasText: "Implementation brief" });
  await briefRow.getByRole("button", { name: "Prepare preview" }).click();
  await expect(page.getByText("Ready for review")).toBeVisible();
  await expect(page.getByText("Review required before use")).toBeVisible();
  await expect(page.getByText("SHA-256 checksum")).toBeVisible();

  const briefDownloadEvent = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download file" }).click();
  const briefDownload = await briefDownloadEvent;
  expect(briefDownload.suggestedFilename()).toMatch(
    /^resolvelab-implementation-brief-[a-f0-9-]+\.md$/,
  );
  const briefPath = await briefDownload.path();
  expect(briefPath).not.toBeNull();
  expect(await readFile(briefPath!, "utf8")).toContain("# ResolveLab implementation brief");

  const n8nRow = page.getByRole("article").filter({ hasText: "n8n pilot template" });
  await n8nRow.getByRole("button", { name: "Prepare preview" }).click();
  await expect(
    page.getByText("Disabled implementation template only", { exact: false }),
  ).toBeVisible();
  const n8nDownloadEvent = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download file" }).click();
  const n8nDownload = await n8nDownloadEvent;
  expect(n8nDownload.suggestedFilename()).toMatch(/^resolvelab-n8n-template-[a-f0-9-]+\.json$/);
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
