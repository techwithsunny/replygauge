# ADR-0036: Numeric email verification and explicit cookie consent

- Status: Accepted
- Date: 2026-08-22
- Scope: public signup, essential cookies, and optional launch instrumentation

## Context

Private uploads require a verified email, but the pre-launch build used a one-hour verification
link and had no production mail transport. The launch build also records a small allowlist of
content-free product events. Even though those events contain no user or workspace identifiers,
visitors need a clear choice before optional measurement begins.

## Decision

1. Password signup triggers a six-digit email verification code through Better Auth's pinned email
   OTP plugin. Codes expire after five minutes, allow at most three failed attempts, rotate on
   resend, and are stored hashed by the authentication verification layer.
2. The OTP plugin overrides link-based email verification. Unverified password sign-in sends a fresh
   code and returns the user to the same bounded verification step. Successful verification returns
   the user to password sign-in; no verification code or link enters logs, traces, analytics, or
   screenshots.
3. Verification sends are limited to three per five minutes and verification requests to ten per
   five minutes at the authentication boundary, in addition to the plugin's attempt controls.
4. Transactional delivery stays behind an internal HTTP interface with no provider SDK types. The
   owner approved the Resend free tier on 2026-08-22. Production uses the HTTPS `/emails` endpoint, a
   sending-only key scoped to `auth.replygauge.app`, and `ReplyGauge <verify@auth.replygauge.app>` as
   the sender. The domain is verified, TLS is enforced, and provider open/click tracking is disabled.
   Dispatch is configured through Resend's Ireland region. Resend documents that account data,
   metadata, logs, and API records are nevertheless stored in the United States, so the privacy
   notice must disclose that scoped transfer and the applicable DPA/SCC safeguards.
5. Essential first-party authentication and security cookies remain host-only, HttpOnly, Secure in
   production, SameSite=Lax, and protected by origin and CSRF checks. They do not require optional
   analytics consent because private workspace access cannot function without them.
6. Anonymous launch events remain off until the visitor chooses **Allow anonymous usage**. Choosing
   **Essential only** preserves all product capability. The first-party `replygauge_consent` choice
   cookie is SameSite=Lax, Secure on HTTPS, scoped to `/`, retained for at most one year, and can be
   changed from the footer.
7. No advertising, cross-site, fingerprinting, file-name, ticket-content, prompt, reply, evidence,
   email, account, workspace, dataset, run, or session field is added to product events.

## Consequences

Signup now has a short, typed proof-of-email step and launch instrumentation has an explicit consent
boundary. Resend processes the recipient address, OTP, and transactional-email metadata and is
listed as a production subprocessor. A delivery test to the account owner's real mailbox returned a
successful provider delivery response. The production release remains blocked until a user completes
signup and verifies an OTP on the deployed `replygauge.app` origin and the consent states are
exercised in browser smoke tests.

## Alternatives considered

- **Keep verification links:** operationally valid but does not satisfy the selected numeric OTP
  experience and makes cross-device verification less direct.
- **Use passwordless OTP sign-in:** deferred because it changes the established password account
  model rather than only verifying ownership at signup.
- **Send events without consent because they are anonymous:** rejected in favor of a clearer privacy
  promise and user-controlled measurement.
- **Add a provider SDK:** rejected because the HTTPS API needs only `fetch`, and avoiding the SDK
  keeps provider types and dependency risk out of the authentication core.

## Specification alignment

The verified-email requirement, bounded authentication controls, first-party cookie posture, and
content-free telemetry boundary implement the [application security requirements](../spec.md#173-application-security),
the [public and authenticated UX inventory](../spec.md#19-ux-and-page-inventory), and the
[public-beta acceptance criteria](../spec.md#21-public-beta-acceptance-criteria). The explicit
analytics choice strengthens the existing launch-event privacy contract without changing its closed
schema.

## Revisit trigger

Revisit if Resend changes its free-tier limits, regions, retention, subprocessors, or transfer terms;
if OTP delivery or abuse rates exceed the configured limits; if account recovery is added; or before
adding any new non-essential browser storage or analytics processor.

## References

- [Better Auth email OTP plugin](https://www.better-auth.com/docs/plugins/email-otp)
- [Resend domain regions](https://resend.com/docs/dashboard/domains/regions)
- [Resend data processing addendum](https://resend.com/legal/dpa)
- [Resend subprocessors](https://resend.com/legal/subprocessors)
- [ADR-0001: Authentication and anonymous sample access](0001-authentication.md)
- [ADR-0033: Privacy-safe launch instrumentation](0033-privacy-safe-launch-instrumentation.md)
