# ReplyGauge privacy inbox Worker

This email-only Cloudflare Worker keeps `privacy@replygauge.app` useful without creating a mailbox
inside the application stack. For every eligible inbound message it:

1. forwards the original message to the existing verified private destination;
2. sends one branded automatic acknowledgement after forwarding succeeds; and
3. leaves all human review and follow-up in the verified destination inbox.

The Worker never reads the raw MIME stream, message body, or attachments. It does not store messages,
publish an HTTP route, enable Worker observability, or log sender, recipient, subject, headers, or
content. Cloudflare Email Routing remains the data processor for transit and forwarding.

## Configuration

`PRIVACY_FORWARD_TO` is the only runtime variable. Store the existing verified destination as a
Worker secret; never add it to `wrangler.jsonc`, shell history, screenshots, tickets, or commits.

```bash
pnpm --filter @replygauge/privacy-email-worker exec wrangler secret put PRIVACY_FORWARD_TO
```

The configuration deliberately sets `workers_dev` to `false`: the Worker must be invoked only by the
Email Routing rule, never through a public HTTP endpoint.

## Verify before deployment

```bash
pnpm --filter @replygauge/privacy-email-worker lint
pnpm --filter @replygauge/privacy-email-worker test
pnpm --filter @replygauge/privacy-email-worker build
```

The build command performs a Wrangler dry run and writes only ignored local output.

## Deploy and route

External activation requires owner approval because it creates a Cloudflare Worker and changes a
production email-routing rule.

1. Deploy with `pnpm --filter @replygauge/privacy-email-worker exec wrangler deploy`.
2. In Cloudflare Email Routing, edit only the active `privacy@replygauge.app` rule.
3. Change its action from the verified destination to the `replygauge-privacy-inbox` Worker.
4. Do not change the MX, SPF, DKIM, catch-all, domain, or destination verification records.
5. Send one synthetic test from an external mailbox that is not the forwarding destination.
6. Confirm exactly one forwarded message and one branded acknowledgement.
7. Confirm the Worker has no HTTP route and no content-bearing logs.

Do not record the test sender, destination, subject, body, Message-ID, or screenshot in the repository.
A content-free pass/fail result and timestamp are sufficient launch evidence.

## Failure and rollback

- Forwarding happens before acknowledgement. If forwarding fails, Cloudflare retries the invocation
  and the Worker does not acknowledge receipt.
- Cloudflare may refuse a reply when the inbound message fails its DMARC or reply-loop checks. The
  original message remains forwarded for human review.
- To roll back, change the `privacy@replygauge.app` rule back to **Send to an email** and select the
  already verified destination. No DNS or public-page change is required.

An automatic acknowledgement is not a privacy-request workflow or a response SLA. The destination
inbox still needs a human owner who monitors and answers it.
