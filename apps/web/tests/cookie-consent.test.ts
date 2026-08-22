import { describe, expect, it } from "vitest";

import {
  allowsAnonymousUsage,
  COOKIE_CONSENT_NAME,
  parseCookieConsent,
} from "../src/lib/cookie-consent";

describe("cookie consent", () => {
  it("accepts only the two documented first-party choices", () => {
    expect(parseCookieConsent(`${COOKIE_CONSENT_NAME}=analytics`)).toBe("analytics");
    expect(parseCookieConsent(`session=synthetic; ${COOKIE_CONSENT_NAME}=essential`)).toBe(
      "essential",
    );
    expect(parseCookieConsent(`${COOKIE_CONSENT_NAME}=advertising`)).toBeNull();
    expect(parseCookieConsent("")).toBeNull();
  });

  it("allows anonymous usage events only after explicit permission", () => {
    expect(allowsAnonymousUsage(`${COOKIE_CONSENT_NAME}=analytics`)).toBe(true);
    expect(allowsAnonymousUsage(`${COOKIE_CONSENT_NAME}=essential`)).toBe(false);
    expect(allowsAnonymousUsage("")).toBe(false);
  });
});
