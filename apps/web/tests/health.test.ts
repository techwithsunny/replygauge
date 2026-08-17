import { describe, expect, it } from "vitest";

import { isHealthResponse } from "@resolvelab/contracts";

import { GET } from "../src/app/api/health/live/route";

describe("web liveness endpoint", () => {
  it("returns the shared health contract without environment details", async () => {
    const response = GET();
    const body: unknown = await response.json();

    expect(response.status).toBe(200);
    expect(response.headers.get("Cache-Control")).toBe("no-store");
    expect(isHealthResponse(body)).toBe(true);
    expect(JSON.stringify(body)).not.toContain("process.env");
  });
});
