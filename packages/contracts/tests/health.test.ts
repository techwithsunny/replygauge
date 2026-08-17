import { describe, expect, it } from "vitest";

import { isHealthResponse } from "../src/index";

describe("isHealthResponse", () => {
  it("accepts a redacted infrastructure health response", () => {
    expect(
      isHealthResponse({
        dependencies: [{ name: "postgres", status: "available" }],
        service: "api",
        status: "ok",
        version: "0.1.0",
      }),
    ).toBe(true);
  });

  it("rejects host details even when the dependency state is valid", () => {
    expect(
      isHealthResponse({
        dependencies: [{ host: "private.internal", name: "postgres", status: "available" }],
        service: "api",
        status: "ok",
        version: "0.1.0",
      }),
    ).toBe(false);
  });

  it("rejects unknown dependency states", () => {
    expect(
      isHealthResponse({
        dependencies: [{ name: "postgres", status: "connected" }],
        service: "api",
        status: "ok",
        version: "0.1.0",
      }),
    ).toBe(false);
  });
});
