# ADR-0030: Public-beta application security boundaries

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-7.1

## Context

ReplyGauge's private upload, evaluation, export, and telemetry paths now cross enough trust boundaries
that implicit framework defaults are insufficient evidence for public-beta review. The repository
needs explicit browser, workspace, model-input, audit, and software-supply-chain controls that remain
testable without a cloud account.

## Decision

1. Every private browser mutation is checked at the Next.js boundary against the exact configured
   origin and Fetch Metadata before its host-only session is exchanged for a short-lived API token.
   Better Auth's own CSRF and origin checks remain explicitly enabled.
2. Production cookies are `HttpOnly`, `Secure`, `SameSite=Lax`, path-scoped, and not shared across
   subdomains. Local HTTP development keeps `Secure` disabled deliberately.
3. Next.js applies a repository-defined CSP and baseline browser headers to every route. Production
   excludes `unsafe-eval`, blocks framing and objects, restricts all resources to the application
   origin plus one validated HTTPS object-upload origin, and enables HSTS. Invalid or insecure
   production upload origins fail closed. `unsafe-inline` remains temporarily necessary for the
   current Next.js rendering strategy and is a documented residual risk.
4. Model text is serialized as JSON inside explicit untrusted-input markers after instruction text.
   Typed operations, per-item/per-collection bounds, outbound privacy scanning, schema validation,
   deterministic safety policy, and budgets remain independent controls; keyword blocking is not
   treated as a prompt-injection solution.
5. Plain UTF-8 CSV is the only input. Size is rejected before parsing, compression/archive signatures
   are rejected, and existing row/column/cell/object-read caps remain enforced.
6. Audit records are workspace-scoped, idempotent, content-free security evidence. Upload creation is
   recorded transactionally, and database constraints reject private-text-shaped top-level fields.
7. GitHub Actions use full commit SHAs. A digest-pinned Trivy image scans locked dependencies, secrets,
   configuration, and the three built production containers in a least-privilege workflow. Runtime
   images remove build-only package managers, uv executables, and dependency caches.

## Consequences

Cross-origin private mutations fail closed when deployment origin configuration is wrong. Static CSP
is materially stronger than no CSP but does not yet provide nonce-based script/style isolation.
Security scanning requires Docker and a current vulnerability database; new high/critical findings
can fail a PR even when source code is unchanged and must be triaged rather than suppressed silently.
Prompt injection remains a model-risk problem, so all consequential decisions still pass evidence,
risk, schema, threshold, and human-review gates.

The first clean-scan pass required scoped Next.js transitive overrides for patched PostCSS and Sharp,
upgrading `cryptography` to 50.0.0, and replacing the version-capped Presidio Anonymizer layer with a
small deterministic span replacer. Presidio Analyzer and ReplyGauge's custom recognisers remain the
detection boundary; the detector/redactor version moved to `presidio-regex-v2` so persisted approvals
cannot silently claim the earlier implementation.

## Alternatives considered

- Relying only on SameSite cookies or framework defaults was rejected because private application
  routes need an independently tested same-origin boundary.
- A synchronizer CSRF token was deferred because exact origin/Fetch Metadata checks plus host-only
  SameSite cookies cover the current same-origin BFF design without client token state.
- Keyword-based prompt-injection blocking was rejected because it is bypassable and creates false
  confidence; structural separation and post-model safety controls are retained instead.
- Movable GitHub Action or scanner tags were rejected in favor of full SHAs and an image digest.
- Uploading SARIF to GitHub was deferred because it requires broader workflow permissions; the private
  repository's blocking job output is sufficient for this packet.

## Specification alignment

This implements WP-7.1 and specification sections 10.3, 14, 17.3, and 20: threat/data-flow review,
cross-workspace authorization, CSRF/CSP/cookies, dependency/container/secret scanning,
prompt-injection/resource-exhaustion tests, and audit-log review. It does not complete the remaining
WP-7.2 through WP-7.5 public-beta gates.

## Revisit trigger

Revisit for nonce-based CSP, cross-domain authentication, a native/mobile client, a new upload type,
provider or prompt architecture changes, private run/export mutation endpoints, SARIF/code scanning,
or production IAM and database-role provisioning.

## References

- [Threat model and data-flow review](../security/threat-model.md)
- [Audit log review](../security/audit-log-review.md)
- [Better Auth security](https://better-auth.com/docs/reference/security)
- [Next.js response headers](https://nextjs.org/docs/app/api-reference/config/next-config-js/headers)
- [GitHub Actions security hardening](https://docs.github.com/en/code-security/tutorials/secure-your-organization/protect-against-threats)
- [Trivy 0.73.0 release](https://github.com/aquasecurity/trivy/releases/tag/v0.73.0)
