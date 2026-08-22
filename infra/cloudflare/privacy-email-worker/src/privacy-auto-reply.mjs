const PRIVACY_ADDRESS = "privacy@replygauge.app";
const REPLY_SUBJECT = "We received your ReplyGauge privacy request";
const MIME_BOUNDARY = "replygauge-privacy-acknowledgement-v1";

const textBody = [
  "ReplyGauge privacy request received",
  "",
  "Thank you for contacting ReplyGauge. Your message has reached the private privacy inbox.",
  "",
  "What happens next",
  "1. A human reviews the request.",
  "2. We may ask you to verify account ownership before disclosing or deleting account data.",
  "3. Any required follow-up will come from privacy@replygauge.app.",
  "",
  "Please do not send support-ticket contents, credentials, passwords, or one-time verification codes by email. If more information is required, we will ask only for what is necessary.",
  "",
  "This acknowledgement is automatic. It confirms receipt but does not mean the request has been completed.",
  "",
  "Privacy details: https://replygauge.app/privacy",
  "",
  "ReplyGauge — Evidence before automation",
].join("\n");

const htmlBody = `<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="color-scheme" content="light">
    <meta name="supported-color-schemes" content="light">
    <title>${REPLY_SUBJECT}</title>
  </head>
  <body style="margin:0;background:#f3f3ed;color:#17211d;font-family:Inter,-apple-system,BlinkMacSystemFont,'Segoe UI',Arial,sans-serif;">
    <div style="display:none;max-height:0;overflow:hidden;opacity:0;color:transparent;">Your message reached the private ReplyGauge privacy inbox.</div>
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="width:100%;background:#f3f3ed;">
      <tr>
        <td align="center" style="padding:40px 16px;">
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:560px;background:#fcfcf8;border:1px solid #c9cec7;">
            <tr>
              <td style="padding:24px 32px;border-bottom:1px solid #c9cec7;">
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                  <tr>
                    <td style="font-size:19px;font-weight:700;letter-spacing:-0.03em;color:#17211d;">ReplyGauge</td>
                    <td align="right" style="font-size:11px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:#0c6347;">Privacy request</td>
                  </tr>
                </table>
              </td>
            </tr>
            <tr>
              <td style="padding:40px 32px 32px;">
                <h1 style="margin:0 0 16px;font-family:Georgia,'Times New Roman',serif;font-size:36px;font-weight:400;line-height:1.08;letter-spacing:-0.035em;color:#17211d;">Your request is in the right place.</h1>
                <p style="margin:0 0 28px;font-size:16px;line-height:1.65;color:#506159;">Thank you for contacting ReplyGauge. Your message has reached the private privacy inbox.</p>
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="width:100%;background:#dcebe3;">
                  <tr>
                    <td style="padding:24px;">
                      <p style="margin:0 0 14px;font-size:11px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:#506159;">What happens next</p>
                      <p style="margin:0 0 10px;font-size:14px;line-height:1.6;color:#17211d;"><strong>1.</strong> A human reviews the request.</p>
                      <p style="margin:0 0 10px;font-size:14px;line-height:1.6;color:#17211d;"><strong>2.</strong> We may ask you to verify account ownership before disclosing or deleting account data.</p>
                      <p style="margin:0;font-size:14px;line-height:1.6;color:#17211d;"><strong>3.</strong> Any required follow-up will come from privacy@replygauge.app.</p>
                    </td>
                  </tr>
                </table>
                <div style="margin:28px 0 0;padding:20px 0 0;border-top:1px solid #dfe3de;">
                  <p style="margin:0;font-size:14px;line-height:1.6;color:#506159;"><strong style="color:#17211d;">Privacy note:</strong> Please do not send support-ticket contents, credentials, passwords, or one-time verification codes by email. If more information is required, we will ask only for what is necessary.</p>
                </div>
                <p style="margin:24px 0 0;font-size:13px;line-height:1.55;color:#506159;">This acknowledgement is automatic. It confirms receipt but does not mean the request has been completed.</p>
                <p style="margin:14px 0 0;font-size:13px;line-height:1.55;"><a href="https://replygauge.app/privacy" style="color:#0c6347;text-decoration:underline;text-underline-offset:3px;">Read the ReplyGauge privacy details</a></p>
              </td>
            </tr>
            <tr>
              <td style="padding:20px 32px;background:#17211d;">
                <p style="margin:0;font-size:12px;line-height:1.5;color:#d7e7df;">ReplyGauge &mdash; Evidence before automation</p>
                <p style="margin:4px 0 0;font-size:11px;line-height:1.5;color:#c8d2cd;">This is an automatic privacy acknowledgement, not marketing.</p>
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>`;

export function shouldAutoReply(message) {
  const sender = normaliseEmailAddress(message.from);
  if (!sender) return false;

  const localPart = sender.slice(0, sender.lastIndexOf("@")).toLowerCase();
  if (/^(mailer-daemon|postmaster)$/u.test(localPart)) return false;
  if (/(?:^|[._-])no-?reply(?:$|[._-])/u.test(localPart)) return false;

  const autoSubmitted = message.headers.get("auto-submitted")?.trim().toLowerCase();
  if (autoSubmitted && autoSubmitted !== "no") return false;
  if (message.headers.has("list-id")) return false;

  const precedence = message.headers.get("precedence")?.trim().toLowerCase();
  if (precedence === "bulk" || precedence === "junk" || precedence === "list") return false;

  const suppress = message.headers.get("x-auto-response-suppress")?.toLowerCase() ?? "";
  return !/(?:all|autoreply|oof)/u.test(suppress);
}

export function buildPrivacyAutoReply(message, now = new Date()) {
  const from = normalisePrivacyAddress(message.to);
  const to = normaliseEmailAddress(message.from);
  if (!from || !to) {
    throw new Error("The privacy acknowledgement requires valid envelope addresses");
  }

  const threadingHeaders = buildThreadingHeaders(message.headers.get("message-id"));
  const raw = [
    `From: ReplyGauge Privacy <${from}>`,
    `To: ${to}`,
    `Subject: ${REPLY_SUBJECT}`,
    `Date: ${now.toUTCString()}`,
    "MIME-Version: 1.0",
    "Auto-Submitted: auto-replied",
    "X-Auto-Response-Suppress: All",
    ...threadingHeaders,
    `Content-Type: multipart/alternative; boundary=\"${MIME_BOUNDARY}\"`,
    "",
    `--${MIME_BOUNDARY}`,
    'Content-Type: text/plain; charset="utf-8"',
    "Content-Transfer-Encoding: 8bit",
    "",
    textBody,
    `--${MIME_BOUNDARY}`,
    'Content-Type: text/html; charset="utf-8"',
    "Content-Transfer-Encoding: 8bit",
    "",
    htmlBody,
    `--${MIME_BOUNDARY}--`,
    "",
  ].join("\r\n");

  return { from, html: htmlBody, raw, subject: REPLY_SUBJECT, text: textBody, to };
}

export async function processPrivacyEmail(message, environment, createEmailMessage) {
  const forwardTo = normaliseEmailAddress(environment.PRIVACY_FORWARD_TO);
  if (!forwardTo || !message.canBeForwarded) {
    message.setReject("Privacy inbox routing is temporarily unavailable");
    return { forwarded: false, replied: false };
  }

  await message.forward(forwardTo, new Headers({ "X-ReplyGauge-Route": "privacy" }));
  if (!shouldAutoReply(message)) return { forwarded: true, replied: false };

  const content = buildPrivacyAutoReply(message);
  try {
    await message.reply(createEmailMessage(content.from, content.to, content.raw));
    return { forwarded: true, replied: true };
  } catch {
    return { forwarded: true, replied: false };
  }
}

function normalisePrivacyAddress(value) {
  const address = normaliseEmailAddress(value);
  return address?.toLowerCase() === PRIVACY_ADDRESS ? PRIVACY_ADDRESS : null;
}

function normaliseEmailAddress(value) {
  if (typeof value !== "string" || value.length > 320 || /[\r\n]/u.test(value)) return null;
  const address = value.trim();
  return /^[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?$/iu.test(address)
    ? address
    : null;
}

function buildThreadingHeaders(value) {
  if (typeof value !== "string" || value.length > 998 || /[\r\n]/u.test(value)) return [];
  const messageId = value.trim();
  if (!/^<[^<>\s]{1,994}>$/u.test(messageId)) return [];
  return [`In-Reply-To: ${messageId}`, `References: ${messageId}`];
}
