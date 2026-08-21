import { afterEach, describe, expect, it } from "vitest";

import { apiBaseUrl, internalHttpEndpoint } from "../src/lib/service-endpoints";

const originalApiBaseUrl = process.env.RESOLVELAB_API_BASE_URL;

afterEach(() => {
  if (originalApiBaseUrl === undefined) delete process.env.RESOLVELAB_API_BASE_URL;
  else process.env.RESOLVELAB_API_BASE_URL = originalApiBaseUrl;
});

describe("private service endpoints", () => {
  it("normalizes a Render hostport without making it public", () => {
    expect(internalHttpEndpoint("resolvelab-api:10000", "http://fallback:8000")).toBe(
      "http://resolvelab-api:10000",
    );
    expect(internalHttpEndpoint("https://api.example.test/", "http://fallback:8000")).toBe(
      "https://api.example.test",
    );
  });

  it("uses the local fallback only when configuration is absent", () => {
    delete process.env.RESOLVELAB_API_BASE_URL;
    expect(apiBaseUrl()).toBe("http://127.0.0.1:8000");

    process.env.RESOLVELAB_API_BASE_URL = "private-api:10000";
    expect(apiBaseUrl()).toBe("http://private-api:10000");
  });

  it("rejects credentials and non-http protocols", () => {
    expect(() => internalHttpEndpoint("https://user:pass@example.test", "unused")).toThrow(
      "without credentials",
    );
    expect(() => internalHttpEndpoint("file:///tmp/socket", "unused")).toThrow("HTTP(S)");
  });
});
