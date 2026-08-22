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

export interface VerificationOtpEmailContent {
  readonly html: string;
  readonly subject: string;
  readonly text: string;
}

export function buildVerificationOtpEmailContent(otp: string): VerificationOtpEmailContent {
  if (!/^\d{6}$/u.test(otp)) {
    throw new Error("The verification email code must contain six digits");
  }

  const subject = "Your ReplyGauge verification code";
  const text = [
    "Verify your email for ReplyGauge",
    "",
    `Your one-time verification code is ${otp}.`,
    "",
    "This code expires in five minutes and can only be used once.",
    "ReplyGauge will never ask you to share this code.",
    "",
    "If you did not request this email, you can safely ignore it.",
    "",
    "ReplyGauge — Evidence before automation",
  ].join("\n");
  const html = `<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="color-scheme" content="light">
    <meta name="supported-color-schemes" content="light">
    <title>${subject}</title>
  </head>
  <body style="margin:0;background:#f3f3ed;color:#17211d;font-family:Inter,-apple-system,BlinkMacSystemFont,'Segoe UI',Arial,sans-serif;">
    <div style="display:none;max-height:0;overflow:hidden;opacity:0;color:transparent;">Your six-digit ReplyGauge code expires in five minutes.</div>
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="width:100%;background:#f3f3ed;">
      <tr>
        <td align="center" style="padding:40px 16px;">
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:560px;background:#fcfcf8;border:1px solid #c9cec7;">
            <tr>
              <td style="padding:24px 32px;border-bottom:1px solid #c9cec7;">
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                  <tr>
                    <td style="font-size:19px;font-weight:700;letter-spacing:-0.03em;color:#17211d;">ReplyGauge</td>
                    <td align="right" style="font-size:11px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:#0c6347;">Secure sign-in</td>
                  </tr>
                </table>
              </td>
            </tr>
            <tr>
              <td style="padding:40px 32px 32px;">
                <h1 style="margin:0 0 16px;font-family:Georgia,'Times New Roman',serif;font-size:36px;font-weight:400;line-height:1.08;letter-spacing:-0.035em;color:#17211d;">Verify your email</h1>
                <p style="margin:0 0 28px;font-size:16px;line-height:1.65;color:#506159;">Use this one-time code to finish creating or accessing your ReplyGauge workspace.</p>
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="width:100%;background:#dcebe3;">
                  <tr>
                    <td align="center" style="padding:24px 16px;">
                      <p style="margin:0 0 8px;font-size:11px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:#506159;">Your verification code</p>
                      <p style="margin:0;font-family:'SFMono-Regular',Consolas,'Liberation Mono',monospace;font-size:34px;font-weight:700;line-height:1;letter-spacing:0.22em;color:#084b37;">${otp}</p>
                    </td>
                  </tr>
                </table>
                <p style="margin:16px 0 0;font-size:13px;line-height:1.55;color:#506159;">Valid for five minutes &middot; One-time use</p>
                <div style="margin:32px 0 0;padding:20px 0 0;border-top:1px solid #dfe3de;">
                  <p style="margin:0;font-size:14px;line-height:1.6;color:#506159;"><strong style="color:#17211d;">Security note:</strong> ReplyGauge will never ask you to share this code. If you did not request it, you can safely ignore this email.</p>
                </div>
              </td>
            </tr>
            <tr>
              <td style="padding:20px 32px;background:#17211d;">
                <p style="margin:0;font-size:12px;line-height:1.5;color:#d7e7df;">ReplyGauge &mdash; Evidence before automation</p>
                <p style="margin:4px 0 0;font-size:11px;line-height:1.5;color:#c8d2cd;">This is an essential account-security email, not marketing.</p>
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>`;

  return { html, subject, text };
}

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
    const content = buildVerificationOtpEmailContent(otp);

    const headers = new Headers({
      "Content-Type": "application/json",
      "User-Agent": "ReplyGauge/1.0",
    });
    if (bearerToken) headers.set("Authorization", `Bearer ${bearerToken}`);
    const response = await fetch(parsedEndpoint, {
      body: JSON.stringify({
        from,
        ...content,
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
