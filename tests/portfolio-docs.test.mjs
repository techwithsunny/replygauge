import assert from "node:assert/strict";
import { access, readFile } from "node:fs/promises";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const caseStudyPath = path.join(root, "docs/case-study.md");

const requiredCaseStudySections = [
  "The customer problem",
  "Architecture and trust boundaries",
  "Evaluation design",
  "Idempotency and failure handling",
  "Observability and cost controls",
  "Privacy trade-offs",
  "Before and after regression results",
  "What remains deliberately out of scope",
  "Reproduce the evidence",
  "Evidence ledger",
];

test("the engineering case study covers the WP-8.2 evidence contract", async () => {
  const contents = await readFile(caseStudyPath, "utf8");

  for (const section of requiredCaseStudySections) {
    assert.match(contents, new RegExp(`^## ${section}$`, "m"), section);
  }

  assert.match(contents, /synthetic[\s>]+fixtures and deterministic test doubles/i);
  assert.match(contents, /not a production benchmark/i);
  assert.match(contents, /\|\s*Projected deflection\s*\|\s*0%\s*\|\s*25%\s*\|/);
  assert.match(contents, /\|\s*Human-review rate\s*\|\s*100%\s*\|\s*75%\s*\|/);
  assert.match(contents, /zero model calls/i);
  assert.doesNotMatch(contents, /production[- ]proven|guaranteed anonymi[sz]ation/i);
});

test("local evidence links in the case study resolve", async () => {
  const contents = await readFile(caseStudyPath, "utf8");
  const links = [...contents.matchAll(/\[[^\]]+\]\(([^)]+)\)/g)].map((match) => match[1]);

  assert.ok(links.length >= 15, "case study should expose a useful evidence ledger");
  for (const link of links) {
    if (/^(?:https?:|#)/.test(link)) continue;
    const target = link.split("#", 1)[0];
    await access(path.resolve(path.dirname(caseStudyPath), target));
  }
});

test("the root README makes the case study discoverable", async () => {
  const readme = await readFile(path.join(root, "README.md"), "utf8");
  assert.match(readme, /\[Engineering case study\]\(docs\/case-study\.md\)/);
});
