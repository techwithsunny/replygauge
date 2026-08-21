#!/usr/bin/env node

import { chromium } from "@playwright/test";
import { mkdir, rename, rm } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const repositoryRoot = fileURLToPath(new URL("../../..", import.meta.url));
const evidenceDir = path.join(repositoryRoot, "docs/evidence/assets");
const temporaryVideoDir = path.join(repositoryRoot, "artifacts/playwright/portfolio-video");
const baseURL = process.env.RESOLVELAB_EVIDENCE_BASE_URL ?? "http://localhost:3000";
const screenshotsOnly = process.argv.includes("--screenshots-only");

await mkdir(evidenceDir, { recursive: true });
await rm(temporaryVideoDir, { force: true, recursive: true });
await mkdir(temporaryVideoDir, { recursive: true });

const browser = await chromium.launch();
const context = await browser.newContext({
  colorScheme: "light",
  reducedMotion: "reduce",
  viewport: { height: 900, width: 1440 },
  ...(screenshotsOnly
    ? {}
    : { recordVideo: { dir: temporaryVideoDir, size: { height: 900, width: 1440 } } }),
});
const page = await context.newPage();
page.setDefaultTimeout(20_000);

async function setCaption(kicker, title, body) {
  await page.evaluate(
    ({ body, kicker, title }) => {
      let caption = document.querySelector("[data-resolvelab-evidence-caption]");
      if (!caption) {
        caption = document.createElement("aside");
        caption.setAttribute("data-resolvelab-evidence-caption", "true");
        Object.assign(caption.style, {
          background: "#102c24",
          border: "1px solid rgba(255, 255, 255, 0.35)",
          bottom: "28px",
          color: "#f7f2e8",
          display: "grid",
          fontFamily: "Arial, sans-serif",
          gap: "4px",
          left: "50%",
          maxWidth: "880px",
          padding: "16px 22px",
          position: "fixed",
          transform: "translateX(-50%)",
          width: "calc(100% - 96px)",
          zIndex: "2147483647",
        });
        caption.innerHTML =
          "<span data-caption-kicker></span><strong data-caption-title></strong><span data-caption-body></span>";
        document.body.append(caption);
      }
      const kickerNode = caption.querySelector("[data-caption-kicker]");
      const titleNode = caption.querySelector("[data-caption-title]");
      const bodyNode = caption.querySelector("[data-caption-body]");
      kickerNode.textContent = kicker;
      titleNode.textContent = title;
      bodyNode.textContent = body;
      Object.assign(kickerNode.style, {
        color: "#e0ad5b",
        fontSize: "11px",
        fontWeight: "700",
        letterSpacing: "0.14em",
        textTransform: "uppercase",
      });
      Object.assign(titleNode.style, { fontSize: "22px", lineHeight: "1.2" });
      Object.assign(bodyNode.style, { fontSize: "14px", lineHeight: "1.45" });
    },
    { body, kicker, title },
  );
}

async function show(selector, durationMs, caption) {
  const target = page.locator(selector);
  await target.scrollIntoViewIfNeeded();
  await setCaption(caption.kicker, caption.title, caption.body);
  await page.waitForTimeout(durationMs);
}

try {
  await page.goto(baseURL, { waitUntil: "networkidle" });
  await setCaption(
    "ResolveLab · 00:00",
    "Evaluate before you automate.",
    "A synthetic, evidence-first test bench for support automation.",
  );
  if (!screenshotsOnly) await page.waitForTimeout(5_000);

  await page.goto(`${baseURL}/sample?autostart=1`, { waitUntil: "networkidle" });
  await page.getByRole("heading", { name: /A cautious 16%/ }).waitFor();

  if (!screenshotsOnly) {
    await show(".results-heading", 8_000, {
      kicker: "ResolveLab · 00:05",
      title: "One run, five honest decision metrics.",
      body: "The 300-ticket sample makes zero model calls and labels projections separately from measurements.",
    });
    await show(".story-guide", 8_000, {
      kicker: "ResolveLab · 00:13",
      title: "Follow the decision in three moments.",
      body: "Repetition is discovered, unsafe automation is rejected, and only then is a bounded pilot measured.",
    });
    await show("#moment-repetition", 11_000, {
      kicker: "Moment one · 00:21",
      title: "Repetition becomes visible.",
      body: "Six categories account for all synthetic tickets, but volume is only the opening signal.",
    });
    await show("#moment-rejection", 12_000, {
      kicker: "Moment two · 00:32",
      title: "Volume is not permission.",
      body: "Password and access work stays behind ownership and identity review gates.",
    });
    await show("#moment-measurement", 12_000, {
      kicker: "Moment three · 00:44",
      title: "A safe candidate earns a bounded pilot.",
      body: "Product how-to is tested on held-out tickets with evidence, confidence, and human fallback.",
    });
    await show(".metric-grid", 10_000, {
      kicker: "Trade-offs · 00:56",
      title: "Quality, coverage, cost, latency, and review stay distinct.",
      body: "Measured, estimated, and heuristic labels prevent a polished number from becoming a false claim.",
    });
  }

  const traceDrawer = page.locator(".trace-drawer");
  if (!(await traceDrawer.evaluate((node) => node.open))) {
    await traceDrawer.locator(":scope > summary").click();
  }
  await traceDrawer.scrollIntoViewIfNeeded();
  if (!screenshotsOnly) {
    await setCaption(
      "Reliability · 01:06",
      "Every activity leaves a content-free decision trail.",
      "Attempts, schemas, durations, versions, and cost remain inspectable without ticket text.",
    );
    await page.waitForTimeout(10_000);
  }

  const failureLab = page.locator(".failure-lab");
  await failureLab.scrollIntoViewIfNeeded();
  await failureLab.getByRole("button", { name: "Run safe simulation" }).click();
  await failureLab.locator(".failure-lab-result").waitFor();
  if (!screenshotsOnly) {
    await setCaption(
      "Failure lab · 01:16",
      "The fallback is visible before the happy path is trusted.",
      "A worker termination is injected safely; bounded retry and terminal behavior are shown without an external outage.",
    );
    await page.waitForTimeout(12_000);
  }

  const evidenceCaption = page.locator("[data-resolvelab-evidence-caption]");
  if ((await evidenceCaption.count()) > 0) {
    await evidenceCaption.evaluate((node) => node.remove());
  }
  await traceDrawer.screenshot({
    animations: "disabled",
    path: path.join(evidenceDir, "activity-trace.png"),
  });
  await failureLab.screenshot({
    animations: "disabled",
    path: path.join(evidenceDir, "worker-termination.png"),
  });

  const video = page.video();
  await context.close();
  if (video) {
    const recordedPath = await video.path();
    const finalPath = path.join(evidenceDir, "resolvelab-product-tour.webm");
    await rm(finalPath, { force: true });
    await rename(recordedPath, finalPath);
  }
} finally {
  if (context.pages().length > 0) await context.close().catch(() => undefined);
  await browser.close();
  await rm(temporaryVideoDir, { force: true, recursive: true });
}

console.log(path.relative(repositoryRoot, evidenceDir));
