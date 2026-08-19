interface VerificationEmailEnvironment {
  readonly [name: string]: string | undefined;
  readonly RESOLVELAB_VERIFICATION_EMAIL_BEARER_TOKEN?: string;
  readonly RESOLVELAB_VERIFICATION_EMAIL_ENDPOINT?: string;
}

export interface VerificationEmail {
  readonly recipient: string;
  readonly verificationUrl: string;
}

export type VerificationEmailSender = (message: VerificationEmail) => Promise<void>;

export function createVerificationEmailSender(
  environment: string,
  variables: VerificationEmailEnvironment = process.env,
): VerificationEmailSender {
  const endpoint = variables.RESOLVELAB_VERIFICATION_EMAIL_ENDPOINT?.trim();
  const bearerToken = variables.RESOLVELAB_VERIFICATION_EMAIL_BEARER_TOKEN?.trim();
  if (!endpoint || ((environment === "staging" || environment === "production") && !bearerToken)) {
    if (environment === "staging" || environment === "production") {
      throw new Error(
        "Verification email endpoint and bearer token must be configured outside local development",
      );
    }
    return async () => undefined;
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

  return async ({ recipient, verificationUrl }) => {
    const headers = new Headers({ "Content-Type": "application/json" });
    if (bearerToken) headers.set("Authorization", `Bearer ${bearerToken}`);
    const response = await fetch(parsedEndpoint, {
      body: JSON.stringify({ recipient, verification_url: verificationUrl }),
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
