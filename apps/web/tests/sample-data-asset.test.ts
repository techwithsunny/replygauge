import { readFile } from "node:fs/promises";

import { describe, expect, it } from "vitest";

describe("public synthetic sample asset", () => {
  it("matches the versioned 300-ticket fixture exactly", async () => {
    const [publicSample, fixture] = await Promise.all([
      readFile(
        new URL("../public/sample-data/replygauge-synthetic-tickets.csv", import.meta.url),
        "utf8",
      ),
      readFile(new URL("../../../fixtures/synthetic/v1/tickets.csv", import.meta.url), "utf8"),
    ]);

    expect(publicSample).toBe(fixture);
    expect(publicSample.trimEnd().split("\n")).toHaveLength(301);
  });
});
