import { afterEach, describe, expect, it, vi } from "vitest";

import { createVerificationEmailSender } from "../src/lib/verification-email";

describe("verification email transport", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("allows account-free local development but requires production delivery", async () => {
    await expect(
      createVerificationEmailSender("development")({
        recipient: "synthetic-owner@example.test",
        verificationUrl: "http://localhost:3000/api/auth/verify-email?token=synthetic",
      }),
    ).resolves.toBeUndefined();
    expect(() => createVerificationEmailSender("production", {})).toThrow(
      "endpoint and bearer token",
    );
  });

  it("requires HTTPS and sends the link through a provider-neutral payload", async () => {
    expect(() =>
      createVerificationEmailSender("production", {
        RESOLVELAB_VERIFICATION_EMAIL_BEARER_TOKEN: "synthetic-transport-token",
        RESOLVELAB_VERIFICATION_EMAIL_ENDPOINT: "http://mailer.example.test/verification",
      }),
    ).toThrow("must use HTTPS");

    const requests: RequestInit[] = [];
    const fetchMock = vi.fn((_input: string | URL | Request, init?: RequestInit) => {
      if (init) requests.push(init);
      return Promise.resolve(new Response(null, { status: 202 }));
    });
    vi.stubGlobal("fetch", fetchMock);
    const sender = createVerificationEmailSender("production", {
      RESOLVELAB_VERIFICATION_EMAIL_BEARER_TOKEN: "synthetic-transport-token",
      RESOLVELAB_VERIFICATION_EMAIL_ENDPOINT: "https://mailer.example.test/verification",
    });

    await sender({
      recipient: "synthetic-owner@example.test",
      verificationUrl: "https://app.example.test/api/auth/verify-email?token=synthetic",
    });

    expect(fetchMock).toHaveBeenCalledWith(
      new URL("https://mailer.example.test/verification"),
      expect.objectContaining({ method: "POST" }),
    );
    const request = requests[0];
    expect(request).toBeDefined();
    if (!request) throw new Error("Expected verification request options");
    expect(request.body).toBe(
      JSON.stringify({
        recipient: "synthetic-owner@example.test",
        verification_url: "https://app.example.test/api/auth/verify-email?token=synthetic",
      }),
    );
    expect(new Headers(request.headers).get("Authorization")).toBe(
      "Bearer synthetic-transport-token",
    );
  });
});
