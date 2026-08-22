import { describe, expect, it } from "vitest";

import { applicationSecurityHeaders } from "../next.config";
import { isTrustedMutationRequest } from "../src/lib/request-security";

const APP_ORIGIN = "https://app.replygauge.example";

function mutation(headers: HeadersInit): Request {
  return new Request(`${APP_ORIGIN}/api/private/datasets/upload-url`, {
    headers,
    method: "POST",
  });
}

describe("private mutation boundary", () => {
  it("accepts only the configured same origin for browser mutations", () => {
    expect(
      isTrustedMutationRequest(
        mutation({ origin: APP_ORIGIN, "sec-fetch-site": "same-origin" }),
        APP_ORIGIN,
      ),
    ).toBe(true);
    expect(
      isTrustedMutationRequest(
        mutation({ origin: "https://attacker.example", "sec-fetch-site": "cross-site" }),
        APP_ORIGIN,
      ),
    ).toBe(false);
    expect(
      isTrustedMutationRequest(
        mutation({ cookie: "replygauge.session=opaque", "sec-fetch-site": "same-origin" }),
        APP_ORIGIN,
      ),
    ).toBe(false);
  });

  it("permits origin-less, cookie-less non-browser callers for later authentication", () => {
    expect(isTrustedMutationRequest(mutation({}), APP_ORIGIN)).toBe(true);
    expect(isTrustedMutationRequest(mutation({}), undefined)).toBe(false);
  });
});

describe("browser security headers", () => {
  it("sets the production policy and keeps development support explicit", () => {
    const production = Object.fromEntries(
      applicationSecurityHeaders("production", "https://uploads.replygauge.example").map(
        ({ key, value }) => [key, value],
      ),
    );
    const development = Object.fromEntries(
      applicationSecurityHeaders("development").map(({ key, value }) => [key, value]),
    );

    expect(production["Content-Security-Policy"]).toContain("frame-ancestors 'none'");
    expect(production["Content-Security-Policy"]).toContain("object-src 'none'");
    expect(production["Content-Security-Policy"]).toContain(
      "connect-src 'self' https://uploads.replygauge.example",
    );
    expect(production["Content-Security-Policy"]).toContain("upgrade-insecure-requests");
    expect(production["Content-Security-Policy"]).not.toContain("'unsafe-eval'");
    expect(production["Strict-Transport-Security"]).toContain("max-age=63072000");
    expect(production["X-Content-Type-Options"]).toBe("nosniff");
    expect(development["Content-Security-Policy"]).toContain("'unsafe-eval'");
    expect(development).not.toHaveProperty("Strict-Transport-Security");
  });

  it("fails closed for invalid and insecure production upload origins", () => {
    const invalid = applicationSecurityHeaders("production", "https://safe.example; script-src *");
    const insecure = applicationSecurityHeaders("production", "http://uploads.example.test");

    expect(invalid[0]?.value).toContain("connect-src 'self'");
    expect(invalid[0]?.value).not.toContain("safe.example");
    expect(insecure[0]?.value).not.toContain("uploads.example.test");
  });
});
