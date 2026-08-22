# ADR-0037: Forward-first privacy inbox acknowledgement

- Status: Accepted
- Date: 2026-08-22

## Context

The public privacy policy publishes `privacy@replygauge.app` for account access and deletion requests.
Cloudflare Email Routing already maps that address to one verified private destination, but a visitor
cannot tell whether delivery succeeded and the application must not become an inbound message store.
An automatic acknowledgement should match ReplyGauge's transactional identity without promising an
unsupported response time, creating reply loops, or putting private message content in application
logs and telemetry.

## Decision

1. Route only `privacy@replygauge.app` through a dedicated Cloudflare Email Routing Worker. The Worker
   has no public HTTP route, storage binding, analytics payload, or application-service dependency.
2. Keep the existing verified destination in the Worker secret `PRIVACY_FORWARD_TO`. The destination
   address is never committed or emitted by tests.
3. Forward the original message before acknowledging it. The Worker never reads the raw MIME stream,
   body, or attachments and disables Worker observability.
4. Build a fixed multipart plain-text and HTML acknowledgement in ReplyGauge's existing email identity.
   It states that receipt is automatic, human review remains pending, and sensitive ticket content,
   credentials, passwords, and OTPs should not be emailed.
5. Do not repeat the original subject or body in the acknowledgement. Thread only a bounded,
   CRLF-free Message-ID when it is syntactically safe.
6. Suppress replies to bounces, postmasters, no-reply senders, list mail, bulk mail, and messages with
   automatic-response suppression headers. Cloudflare's DMARC and reply-reference gates remain an
   additional platform control.
7. If acknowledgement fails after forwarding, retain the successful forward and expose no PII-bearing
   error log. If routing is unconfigured or cannot forward, reject rather than claim receipt.

## Consequences

- The public address has an immediate, professional acknowledgement while a human remains accountable
  for substantive privacy responses.
- Inbound message content stays out of ReplyGauge's VPS, PostgreSQL, object storage, telemetry, and
  source repository.
- Cloudflare remains a processor for the inbound message and forwarding path already disclosed in the
  privacy policy.
- The acknowledgement is best effort: DMARC failures and loop-protection rules can prevent a reply
  even when forwarding succeeds.
- External activation adds one email-only Worker invocation per inbound message. Portfolio traffic is
  expected to remain within Cloudflare Workers Free limits; enabling a paid Workers plan still requires
  separate owner approval.

## Alternatives considered

- **Receive messages through the ReplyGauge web/API stack:** rejected because it adds raw message and
  attachment ingestion, webhook authentication, retention, deletion, and telemetry risks.
- **Use Resend inbound webhooks:** rejected because it would require a second inbound domain or replace
  the active apex-domain MX path and would send message content through the application webhook.
- **Send the acknowledgement before forwarding:** rejected because the sender could receive a false
  confirmation when the human destination did not receive the request.
- **Include an invented ticket number or response SLA:** rejected because no case-management system or
  measured staffing commitment exists.
- **Keep forwarding without acknowledgement:** operationally simple but leaves the sender uncertain
  and does not satisfy the public-product support expectation.

## Specification alignment

This decision extends the privacy-request contact path in
[specification section 17](../spec.md#17-privacy-security-and-retention) without changing ticket-data
retention or evaluation behavior. It preserves the provider and telemetry boundaries in ADR-0025, the
public privacy documentation in WP-7.3, and the transactional email identity established by ADR-0036.

## Revisit trigger

Revisit when privacy-request volume requires case management, more than one human reviewer needs
shared ownership, legal advice sets a formal response SLA, Cloudflare changes Email Routing reply
limits or pricing, or an approved helpdesk can meet the same privacy boundary.

## References

- [Privacy policy](../../apps/web/src/app/privacy/page.tsx)
- [Privacy inbox Worker](../../infra/cloudflare/privacy-email-worker/README.md)
- [ADR-0025: Application telemetry boundary](0025-application-telemetry-boundary.md)
- [ADR-0036: Email OTP and cookie consent](0036-email-otp-and-cookie-consent.md)
