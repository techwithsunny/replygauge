# ADR-0010: Authentication schema and workspace enforcement

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-2.1

## Context

WP-2.1 introduces the first private product state. ResolveLab must distinguish identity ownership
from application authorization, migrate existing local databases without deleting volumes, and make
a cross-workspace lookup indistinguishable from a missing resource. The public synthetic sample must
continue working without an account.

## Decision

1. Better Auth owns identity, credential, session, verification, and signing-key tables in the
   dedicated PostgreSQL `auth` schema. ResolveLab never reads password hashes or session tokens.
2. ResolveLab owns `workspaces`, `datasets`, and `evaluation_runs` in the `application` schema. One
   authenticated owner receives one workspace, created idempotently on first private access.
3. The initial sign-in method is local email and password with a 12-character minimum. Email
   verification, recovery email, and social login are deliberately deferred until a mail or identity
   provider is separately approved. The interface states that local development sends no email.
4. The Next.js server exchanges an `HttpOnly`, `SameSite=Lax` session cookie for a 15-minute Ed25519
   JWT. FastAPI accepts only the expected algorithm, issuer, audience, expiry, issued-at time, and
   subject from the web application's JWKS endpoint. Workspace roles are never trusted from the JWT.
5. Every private route loads the subject's workspace. Dataset and run repositories require that
   workspace identifier, use an explicit ownership predicate, and set a transaction-local PostgreSQL
   workspace context. Row-level security is enabled and forced on those resource tables as defense in
   depth.
6. Missing resources and resources owned by another workspace return the same `404` status and safe
   response body. Authentication failures return one generic `401`; credentials are never logged.
7. Local Compose uses a one-shot, tracked migration service rather than PostgreSQL's first-volume-only
   initialization directory. Production will run the same ordered SQL through a deployment migration
   job before application rollout.
8. Browser tests use a separate `resolvelab_e2e` database and a public test-fixture signing key. Test
   identities and JWKS material never share storage with a developer's local account.

## Consequences

### Positive

- Authentication can change without moving ResolveLab's authorization rules into an identity vendor.
- Existing local database volumes advance without destructive reset instructions.
- A programming error in a repository query still meets a database row policy before returning a
  private dataset or run.
- CI exercises account creation and repeat sign-in without an external account or paid service.

### Costs and risks

- Self-hosted password authentication requires timely Better Auth and cryptography updates.
- Email verification and password recovery are unavailable in this milestone, so WP-2.2 must not be
  presented as production-ready until a recovery policy is approved.
- The web application's signing-key table contains private key material and therefore requires the
  same production secret-management, backup, and access controls as session data.
- Database owners can bypass row-level security; production application roles must not own the
  protected tables.

## Alternatives considered

- **Put workspace roles in JWT claims:** rejected because membership changes would remain trusted until
  token expiry and authorization would be coupled to the identity layer.
- **Use only application query predicates:** rejected because row-level security provides useful
  defense in depth for future repository code.
- **Use only row-level security:** rejected because every repository method should make its ownership
  requirement explicit and remain testable without PostgreSQL.
- **Keep `/docker-entrypoint-initdb.d`:** rejected because it cannot migrate an existing named volume.
- **Add a hosted email or social provider now:** rejected because WP-2.1 needs no paid service and the
  owner has not approved an external account or recurring cost.

## Specification alignment

This implements the isolated-workspace MVP requirement in [section 5.2](../spec.md#52-minimum-viable-product),
the authenticated-upload precondition in [FR-002](../spec.md#81-ingestion-and-privacy), the data model
in [section 12](../spec.md#12-data-model), and the application-security requirements in
[section 17.3](../spec.md#173-application-security). Uploads remain absent until WP-2.2.

## Revisit trigger

Revisit before deployment to define separate database ownership/application roles, production key
storage, email verification, recovery, and abuse controls; when multi-member workspaces are added; or
if Better Auth changes its schema or JWT/JWKS compatibility contract.

## References

- [ADR-0001: Authentication and anonymous sample access](0001-authentication.md)
- [Better Auth PostgreSQL adapter](https://better-auth.com/docs/adapters/postgresql)
- [Better Auth JWT plugin](https://better-auth.com/docs/plugins/jwt)
- [PostgreSQL row security policies](https://www.postgresql.org/docs/17/ddl-rowsecurity.html)
