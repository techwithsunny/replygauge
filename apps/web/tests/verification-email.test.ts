import { afterEach, describe, expect, it, vi } from "vitest";

import { createVerificationOtpEmailSender } from "../src/lib/verification-email";

describe("verification email transport", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("allows account-free local development but requires production delivery", async () => {
    await expect(
      createVerificationOtpEmailSender("development")({
        otp: "123456",
        recipient: "synthetic-owner@example.test",
      }),
    ).resolves.toBeUndefined();
    expect(() => createVerificationOtpEmailSender("production", {})).toThrow(
      "endpoint, bearer token, and from address",
    );
  });

  it("requires HTTPS and sends a bounded six-digit challenge", async () => {
    expect(() =>
      createVerificationOtpEmailSender("production", {
        RESOLVELAB_VERIFICATION_EMAIL_BEARER_TOKEN: "synthetic-transport-token",
        RESOLVELAB_VERIFICATION_EMAIL_ENDPOINT: "http://mailer.example.test/verification",
        RESOLVELAB_VERIFICATION_EMAIL_FROM: "ReplyGauge <verify@example.test>",
      }),
    ).toThrow("must use HTTPS");

    const requests: RequestInit[] = [];
    const fetchMock = vi.fn((_input: string | URL | Request, init?: RequestInit) => {
      if (init) requests.push(init);
      return Promise.resolve(new Response(null, { status: 202 }));
    });
    vi.stubGlobal("fetch", fetchMock);
    const sender = createVerificationOtpEmailSender("production", {
      RESOLVELAB_VERIFICATION_EMAIL_BEARER_TOKEN: "synthetic-transport-token",
      RESOLVELAB_VERIFICATION_EMAIL_ENDPOINT: "https://mailer.example.test/verification",
      RESOLVELAB_VERIFICATION_EMAIL_FROM: "ReplyGauge <verify@example.test>",
    });

    await sender({
      otp: "123456",
      recipient: "synthetic-owner@example.test",
    });

    expect(fetchMock).toHaveBeenCalledWith(
      new URL("https://mailer.example.test/verification"),
      expect.objectContaining({ method: "POST" }),
    );
    const request = requests[0];
    expect(request).toBeDefined();
    if (!request) throw new Error("Expected verification request options");
    const body = JSON.parse(String(request.body)) as Record<string, unknown>;
    expect(body).toMatchObject({
      from: "ReplyGauge <verify@example.test>",
      subject: "Your ReplyGauge verification code",
      to: ["synthetic-owner@example.test"],
    });
    expect(body.text).toContain("123456");
    expect(String(body.text)).not.toContain("verification_url");
    expect(new Headers(request.headers).get("Authorization")).toBe(
      "Bearer synthetic-transport-token",
    );
    expect(new Headers(request.headers).get("User-Agent")).toBe("ReplyGauge/1.0");
  });
});
