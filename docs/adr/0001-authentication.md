# ADR-0001: Authentication and anonymous sample access

- Status: Accepted
- Date: 2026-08-17
- Scope: WP-0.2; implementation begins in WP-2.1

## Context

ReplyGauge must let a visitor run the public synthetic sample without friction, while accepting a private upload only from an authenticated user in an isolated workspace. The web application and Python API need a shared, verifiable identity without coupling authorization rules to a hosted identity vendor. Local development must remain account-free, and no authentication dependency or service should be added before its roadmap packet.

Authentication answers who the caller is. Workspace membership and object-level authorization remain application-domain concerns and must be enforced by the API and database for every private resource.

## Decision

1. The public synthetic sample remains anonymous. Anonymous runs cannot accept uploads, create durable workspaces, export private artifacts, or access another run. They are rate-limited and use only immutable bundled data.
2. User uploads require authentication before a signed upload URL or dataset record can be created.
3. WP-2.1 will implement self-hosted **Better Auth** in the Next.js application, backed by PostgreSQL in a dedicated `auth` schema. Adding and pinning that production dependency still requires owner approval at WP-2.1.
4. The browser uses secure, `HttpOnly`, `SameSite` cookies with CSRF protection. The web layer exchanges the session for a short-lived, audience-bound JWT when calling FastAPI.
5. FastAPI verifies JWT signatures against a cached JWKS published by the web application. It validates issuer, audience, expiry, and subject locally; it does not call the web application on every request.
6. JWTs contain only a stable subject and minimal authentication claims. Workspace roles are loaded from ReplyGauge-owned tables on every authorization-sensitive request rather than trusted from a long-lived token.
7. Authentication tables, workspace tables, and application data have separate migration ownership. Deleting an account triggers the application deletion workflow before the authentication identity is removed.
8. Sign-in methods, mail delivery, recovery policy, and optional social providers are selected during WP-2.1 after threat modelling and cost review; custom password or token handling will not be invented in WP-0.2.
9. Email/password with numeric email verification remains the dependable default. Google OAuth is
   an optional Better Auth social provider and is enabled only when both server-side client
   credentials are present. The production redirect URI is fixed to
   `https://replygauge.app/api/auth/callback/google`; no Google secret enters the browser bundle.
10. ReplyGauge does not present a “Sign in with ChatGPT” action. OpenAI's public developer
    documentation does not define ChatGPT accounts as an OAuth or OpenID Connect identity provider
    for arbitrary third-party applications. The OpenAI API credential and workload-identity flows
    authenticate applications and infrastructure, not ReplyGauge end users. Revisit only if OpenAI
    publishes a supported end-user identity-provider contract.

## Consequences

### Positive

- The public portfolio experience has no login wall or model cost.
- Local development and CI do not require a third-party authentication account.
- The API can verify short-lived credentials without sharing cookie-session internals or calling an external provider.
- ReplyGauge owns authorization and workspace isolation even if the identity implementation changes.

### Costs and risks

- The project owns authentication upgrades, migrations, cookie configuration, recovery flows, and security testing.
- Email delivery or social login may introduce a separately approved provider later.
- Google sign-in requires an owner-managed OAuth client and exact redirect-URI configuration, but
  it uses the already-pinned Better Auth dependency and does not add a new runtime package.
- JWKS caching and signing-key rotation require explicit overlap and failure tests.
- Anonymous abuse controls must not create fingerprinting telemetry or retain raw IP addresses longer than necessary.

## Alternatives considered

- **WorkOS AuthKit:** strong managed authentication and organization features, but production setup requires billing details and a custom auth domain may add recurring cost. It would also make local development and the product more vendor-dependent.
- **Clerk:** fast Next.js integration and a generous entry tier, but identity, sessions, UI, and pricing become tightly coupled to one hosted service.
- **Auth.js:** viable and widely used, but Better Auth offers a more cohesive self-hosted TypeScript surface for sessions, rate limiting, and JWT/JWKS integration.
- **Custom authentication:** rejected because credential storage and recovery are not ReplyGauge's differentiating work and would create unnecessary security risk.
- **Require login for sample mode:** rejected because it weakens the public demo and is not required for synthetic, non-user-specific data.

## Specification alignment

This decision implements the anonymous demo slice in [section 5.1](../spec.md#51-demo-slice), the upload-authentication requirement in [section 8.1](../spec.md#81-ingestion-and-privacy), and the workspace and cookie controls in [section 17.3](../spec.md#173-application-security). It introduces no specification deviation.

## Revisit trigger

Revisit before WP-2.1 if Better Auth lacks a required security property, stable JWT/JWKS support, or a supported migration path; after an independent authentication threat review; if OpenAI publishes a supported third-party end-user identity provider; or when enterprise SSO, organization-managed identities, or compliance requirements enter scope.

## References

- [Better Auth introduction](https://better-auth.com/docs/introduction)
- [Better Auth JWT and JWKS plugin](https://better-auth.com/docs/plugins/jwt)
- [Better Auth PostgreSQL adapter](https://better-auth.com/docs/adapters/postgresql)
- [Better Auth Google provider](https://better-auth.com/docs/authentication/google)
- [OpenAI API authentication](https://developers.openai.com/api/reference/overview#authentication)
- [WorkOS AuthKit environments](https://workos.com/docs/authkit/environments)
- [WorkOS pricing](https://workos.com/pricing)
