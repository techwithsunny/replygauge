import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const adrDirectory = new URL("../docs/adr/", import.meta.url);
const indexPath = new URL("README.md", adrDirectory);

const records = [
  "0001-authentication.md",
  "0002-hosting-and-environments.md",
  "0003-model-provider-and-gateway.md",
  "0004-data-location-and-retention.md",
  "0005-m1-orchestration.md",
  "0006-telemetry-backend.md",
  "0007-n8n-export-version.md",
  "0008-evaluation-release-thresholds.md",
  "0009-cross-language-contract-conformance.md",
  "0023-idempotency-and-dead-letters.md",
  "0031-abuse-and-cost-admission.md",
  "0032-deployment-and-operations.md",
  "0033-privacy-safe-launch-instrumentation.md",
  "0034-r2-compatible-presigned-put.md",
  "0035-replygauge-product-identity.md",
  "0036-email-otp-and-cookie-consent.md",
  "0037-privacy-inbox-auto-reply.md",
  "0038-langgraph-draft-workflow.md",
  "0040-consent-before-claude.md",
];

const requiredSections = [
  "Context",
  "Decision",
  "Consequences",
  "Alternatives considered",
  "Specification alignment",
  "Revisit trigger",
  "References",
];

test("accepted ADRs have the required record structure", async () => {
  for (const file of records) {
    const contents = await readFile(new URL(file, adrDirectory), "utf8");
    const id = file.slice(0, 4);

    assert.match(contents, new RegExp(`^# ADR-${id}: .+`, "m"), file);
    assert.match(contents, /^- Status: Accepted$/m, file);
    assert.match(contents, /^- Date: \d{4}-\d{2}-\d{2}$/m, file);

    for (const section of requiredSections) {
      assert.match(contents, new RegExp(`^## ${section}$`, "m"), `${file}: ${section}`);
    }

    assert.match(contents, /\(\.\.\/spec\.md#[^)]+\)/, `${file}: specification link`);
  }
});

test("the ADR index links every accepted decision", async () => {
  const index = await readFile(indexPath, "utf8");

  for (const file of records) {
    assert.match(index, new RegExp(`\\(${file.replace(".", "\\.")}\\)`), file);
  }

  assert.match(index, /^## Specification decision register$/m);
  assert.match(index, /^## Specification deviations$/m);
  assert.match(index, /ADR-0005/);
});
