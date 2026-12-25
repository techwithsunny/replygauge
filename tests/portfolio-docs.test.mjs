import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { access, readFile, readdir } from "node:fs/promises";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const caseStudyPath = path.join(root, "docs/case-study.md");

async function listEvidenceArtifacts(directory, prefix = "") {
  const entries = await readdir(directory, { withFileTypes: true });
  const artifacts = await Promise.all(
    entries.map(async (entry) => {
      const artifactPath = path.posix.join(prefix, entry.name);
      if (entry.isDirectory()) {
        return listEvidenceArtifacts(path.join(directory, entry.name), artifactPath);
      }
      return artifactPath === "manifest.json" ? [] : [artifactPath];
    }),
  );

  return artifacts.flat().sort();
}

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

test("the WP-8.3 evidence pack exposes every required review artifact", async () => {
  const [index, architecture, videoScript, contributing, readme] = await Promise.all([
    readFile(path.join(root, "docs/evidence/README.md"), "utf8"),
    readFile(path.join(root, "docs/evidence/architecture.md"), "utf8"),
    readFile(path.join(root, "docs/evidence/product-video-script.md"), "utf8"),
    readFile(path.join(root, "CONTRIBUTING.md"), "utf8"),
    readFile(path.join(root, "README.md"), "utf8"),
  ]);

  for (const artifact of [
    "assets/replygauge-product-tour.webm",
    "assets/activity-trace.png",
    "assets/worker-termination.png",
    "architecture.md",
    "sample-implementation-brief.md",
    "public-regression-summary.md",
    "product-video-script.md",
  ]) {
    assert.match(index, new RegExp(artifact.replaceAll(".", "\\.")), artifact);
    await access(path.join(root, "docs/evidence", artifact));
  }

  assert.match(index, /http:\/\/localhost:3000\/sample\?autostart=1/);
  assert.match(index, /synthetic/i);
  assert.match(index, /not customer results/i);
  assert.match(architecture, /^```mermaid$/m);
  assert.match(architecture, /Provider-neutral model gateway/);
  assert.match(videoScript, /00:00–00:05/);
  assert.match(videoScript, /01:16–01:30/);
  assert.match(contributing, /one roadmap packet at a time/i);
  assert.match(contributing, /open source under the \[MIT licence\]\(LICENSE\)/);
  assert.match(readme, /\[Portfolio evidence pack\]\(docs\/evidence\/README\.md\)/);
  assert.match(readme, /\[Contribution guide\]\(CONTRIBUTING\.md\)/);
});

test("the evidence manifest verifies every committed artifact byte", async () => {
  const evidenceRoot = path.join(root, "docs/evidence");
  const manifest = JSON.parse(await readFile(path.join(evidenceRoot, "manifest.json"), "utf8"));
  assert.equal(manifest.contract_version, "1.0.0");
  assert.equal(manifest.data_classification, "synthetic_public_evidence");
  assert.ok(manifest.artifacts.length >= 8);
  assert.deepEqual(
    manifest.artifacts.map((artifact) => artifact.path).sort(),
    await listEvidenceArtifacts(evidenceRoot),
  );

  for (const artifact of manifest.artifacts) {
    const bytes = await readFile(path.join(evidenceRoot, artifact.path));
    assert.equal(bytes.byteLength, artifact.size_bytes, artifact.path);
    assert.equal(createHash("sha256").update(bytes).digest("hex"), artifact.sha256, artifact.path);
  }

  const video = await readFile(path.join(evidenceRoot, "assets/replygauge-product-tour.webm"));
  const trace = await readFile(path.join(evidenceRoot, "assets/activity-trace.png"));
  const failure = await readFile(path.join(evidenceRoot, "assets/worker-termination.png"));
  assert.deepEqual([...video.subarray(0, 4)], [0x1a, 0x45, 0xdf, 0xa3]);
  assert.deepEqual([...trace.subarray(0, 8)], [137, 80, 78, 71, 13, 10, 26, 10]);
  assert.deepEqual([...failure.subarray(0, 8)], [137, 80, 78, 71, 13, 10, 26, 10]);
  assert.ok(video.byteLength > 100_000);
  assert.ok(trace.byteLength > 10_000);
  assert.ok(failure.byteLength > 10_000);
});
