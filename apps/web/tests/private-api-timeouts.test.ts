import { describe, expect, it } from "vitest";

import { PRIVATE_API_TIMEOUT_MS } from "../src/lib/private-api";

describe("private API time budgets", () => {
  it("gives CPU-bound privacy work enough time without removing its deadline", () => {
    expect(PRIVATE_API_TIMEOUT_MS.default).toBe(12_000);
    expect(PRIVATE_API_TIMEOUT_MS.validation).toBe(30_000);
    expect(PRIVATE_API_TIMEOUT_MS.analysis).toBe(60_000);
    expect(PRIVATE_API_TIMEOUT_MS.privacy).toBe(120_000);
    expect(Math.max(...Object.values(PRIVATE_API_TIMEOUT_MS))).toBeLessThanOrEqual(120_000);
  });
});
