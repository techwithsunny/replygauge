import { EmailMessage } from "cloudflare:email";

import { processPrivacyEmail } from "./privacy-auto-reply.mjs";

export default {
  async email(message, environment) {
    await processPrivacyEmail(
      message,
      environment,
      (from, to, raw) => new EmailMessage(from, to, raw),
    );
  },
};
