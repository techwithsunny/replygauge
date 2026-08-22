interface VerificationEmailEnvironment {
  readonly [name: string]: string | undefined;
  readonly RESOLVELAB_VERIFICATION_EMAIL_BEARER_TOKEN?: string;
  readonly RESOLVELAB_VERIFICATION_EMAIL_ENDPOINT?: string;
  readonly RESOLVELAB_VERIFICATION_EMAIL_FROM?: string;
}

export interface VerificationOtpEmail {
  readonly otp: string;
  readonly recipient: string;
}

export type VerificationOtpEmailSender = (message: VerificationOtpEmail) => Promise<void>;

export function createVerificationOtpEmailSender(
  environment: string,
  variables: VerificationEmailEnvironment = process.env,
): VerificationOtpEmailSender {
  const endpoint = variables.RESOLVELAB_VERIFICATION_EMAIL_ENDPOINT?.trim();
  const bearerToken = variables.RESOLVELAB_VERIFICATION_EMAIL_BEARER_TOKEN?.trim();
  const from = variables.RESOLVELAB_VERIFICATION_EMAIL_FROM?.trim();
  if (
    !endpoint ||
    ((environment === "staging" || environment === "production") && (!bearerToken || !from))
  ) {
    if (environment === "staging" || environment === "production") {
      throw new Error(
        "Verification email endpoint, bearer token, and from address must be configured outside local development",
      );
    }
    return async () => undefined;
  }
  if (from && (from.length > 320 || /[\r\n]/u.test(from))) {
    throw new Error("The verification email from address is invalid");
  }

  let parsedEndpoint: URL;
  try {
    parsedEndpoint = new URL(endpoint);
  } catch {
    throw new Error("The verification email endpoint must be a valid absolute URL");
  }
  if (parsedEndpoint.username || parsedEndpoint.password) {
    throw new Error("The verification email endpoint must not contain credentials");
  }
  if (
    (environment === "staging" || environment === "production") &&
    parsedEndpoint.protocol !== "https:"
  ) {
    throw new Error("The verification email endpoint must use HTTPS outside local development");
  }

  return async ({ otp, recipient }) => {
    if (!/^\d{6}$/u.test(otp)) {
      throw new Error("The verification email code must contain six digits");
    }

    const headers = new Headers({
      "Content-Type": "application/json",
      "User-Agent": "ReplyGauge/1.0",
    });
    if (bearerToken) headers.set("Authorization", `Bearer ${bearerToken}`);
    const response = await fetch(parsedEndpoint, {
      body: JSON.stringify({
        from,
        html: [
          "<p>Your ReplyGauge email verification code is:</p>",
          `<p style=\"font-size:28px;font-weight:700;letter-spacing:0.18em\">${otp}</p>`,
          "<p>It expires in five minutes. If you did not request this code, you can ignore this email.</p>",
        ].join(""),
        subject: "Your ReplyGauge verification code",
        text: `Your ReplyGauge email verification code is ${otp}. It expires in five minutes. If you did not request this code, you can ignore this email.`,
        to: [recipient],
      }),
      cache: "no-store",
      headers,
      method: "POST",
      signal: AbortSignal.timeout(8_000),
    });
    if (!response.ok) {
      throw new Error("The verification email transport rejected delivery");
    }
  };
}
