# ADR-0035: ReplyGauge public product identity with a stable technical namespace

- Status: Accepted
- Date: 2026-08-22
- Scope: public product identity and pre-launch compatibility

## Context

The evaluator was developed under the private GitHub repository `resolvelab` and an earlier product
identity reflected in its history. Before public launch, the owner selected **ReplyGauge** and
`replygauge.app` as the customer-facing identity. The application, documentation, exports, evidence
pack, API descriptions, and operational dashboards must present one coherent product name.

The lowercase `resolvelab` namespace is already embedded in package names, Python import paths,
environment variables, PostgreSQL roles and databases, Temporal queues, durable UUID inputs,
telemetry fields, deployment paths, migrations, and backup procedures. Replacing those identifiers
would create migration and rollback risk without improving the public experience.

## Decision

1. The public product name is **ReplyGauge** and the canonical product domain is
   `https://replygauge.app`.
2. User-visible application copy, metadata, API titles, generated artifact titles and filenames,
   public documentation, portfolio evidence, email templates, and consent language use ReplyGauge.
3. The GitHub repository may be renamed from `resolvelab` to `replygauge` only after this change is
   merged and the deployment and release checks pass. GitHub redirects and every deployment remote
   must be verified during that operation.
4. Existing lowercase technical identifiers remain stable, including `RESOLVELAB_*`,
   `@resolvelab/*`, `resolvelab_*`, `resolvelab-*`, `/opt/resolvelab`, database names, task queues,
   telemetry attributes, migration history, and deterministic identifier inputs.
5. New user-visible identifiers use ReplyGauge. New internal identifiers may use `replygauge` only
   when they do not fork an existing compatibility surface; the authentication cookie prefix and
   consent cookie use `replygauge` because production has not yet accepted users.

## Consequences

The product presents one launch identity without a risky infrastructure migration. Reviewers may
still see the legacy technical namespace in code and operations; this ADR makes that deliberate and
auditable. A future internal namespace migration requires its own compatibility plan and is not a
branding task.

## Alternatives considered

- **Rename every technical identifier now:** rejected because it expands a public-brand change into
  database, queue, telemetry, package, deployment, and deterministic-ID migrations.
- **Keep the earlier public name:** rejected because it conflicts with the purchased domain and the
  owner's selected product identity.
- **Market both names:** rejected because two active names would confuse users and reviewers.

## Specification alignment

This keeps the single-product positioning and inspectable public experience required by
[sections 1 through 3](../spec.md#1-product-summary) and applies that identity consistently to the
[public page inventory and UX requirements](../spec.md#19-ux-and-page-inventory). Retaining the
technical namespace preserves the stable contracts and migration history required by the target
architecture without exposing a second product identity.

## Revisit trigger

Revisit after the launch change is merged and production smoke tests pass, when the GitHub repository
can be renamed with redirects and deployment remotes verified. A later technical namespace migration
requires a separate compatibility ADR.

## References

- [WP-8.5: ReplyGauge launch identity, email OTP, and cookie consent](../roadmap.md#wp-85--replygauge-launch-identity-email-otp-and-cookie-consent)
- [ReplyGauge product and technical specification](../spec.md)
- [ADR-0032: Deployment topology and operational release gates](0032-deployment-and-operations.md)
