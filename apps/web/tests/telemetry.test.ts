import { describe, expect, it } from "vitest";

import { isExportableServerSpan, safeTelemetryAttributes } from "../src/lib/telemetry";

describe("server telemetry allowlist", () => {
  it("accepts safe route templates and aggregate fields", () => {
    expect(
      safeTelemetryAttributes({
        "http.request.method": "POST",
        "http.response.status_code": 200,
        "http.route": "/api/v1/datasets/{dataset_id}",
      }),
    ).toEqual({
      "http.request.method": "POST",
      "http.response.status_code": 200,
      "http.route": "/api/v1/datasets/{dataset_id}",
    });
  });

  it("rejects ticket content, query values, and unapproved keys", () => {
    expect(() =>
      safeTelemetryAttributes({ "ticket.text": "synthetic-canary@example.test" }),
    ).toThrow("not allowlisted");
    expect(() =>
      safeTelemetryAttributes({ "http.route": "/sample?email=synthetic-canary@example.test" }),
    ).toThrow("unsafe");
  });

  it("exports only ReplyGauge-owned spans with an allowlisted payload", () => {
    expect(
      isExportableServerSpan("resolvelab-web", {
        "http.request.method": "GET",
        "http.route": "/sample",
      }),
    ).toBe(true);
    expect(isExportableServerSpan("next.js", { "http.route": "/sample" })).toBe(false);
    expect(
      isExportableServerSpan("resolvelab-web", {
        "http.url": "https://example.test/?email=synthetic-canary@example.test",
      }),
    ).toBe(false);
    expect(isExportableServerSpan("resolvelab-web", { "http.response.status_code": [200] })).toBe(
      false,
    );
  });
});
