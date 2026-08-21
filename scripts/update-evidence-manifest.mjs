#!/usr/bin/env node

import { createHash } from "node:crypto";
import { readdir, readFile, stat, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const repositoryRoot = fileURLToPath(new URL("../", import.meta.url));
const evidenceRoot = path.join(repositoryRoot, "docs/evidence");
const manifestPath = path.join(evidenceRoot, "manifest.json");

async function walk(directory) {
  const entries = await readdir(directory, { withFileTypes: true });
  const files = [];
  for (const entry of entries.sort((left, right) => left.name.localeCompare(right.name))) {
    const absolute = path.join(directory, entry.name);
    if (entry.isDirectory()) files.push(...(await walk(absolute)));
    if (entry.isFile() && absolute !== manifestPath) files.push(absolute);
  }
  return files;
}

const artifacts = [];
for (const absolute of await walk(evidenceRoot)) {
  const bytes = await readFile(absolute);
  const metadata = await stat(absolute);
  artifacts.push({
    path: path.relative(evidenceRoot, absolute).split(path.sep).join("/"),
    sha256: createHash("sha256").update(bytes).digest("hex"),
    size_bytes: metadata.size,
  });
}

const manifest = {
  contract_version: "1.0.0",
  data_classification: "synthetic_public_evidence",
  generated_from: "checked-in synthetic fixtures and deterministic local execution",
  artifacts,
};
await writeFile(manifestPath, `${JSON.stringify(manifest, null, 2)}\n`, "utf8");
console.log(path.relative(repositoryRoot, manifestPath));
