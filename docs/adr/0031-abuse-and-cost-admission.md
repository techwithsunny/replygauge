# ADR-0031: Layered abuse and cost admission

- Status: Accepted
- Date: 2026-08-19
- Scope: WP-7.2

## Context

The anonymous sample and authenticated workspace now expose enough compute and storage boundaries to
need explicit admission controls before invited public access. WP-5.3 added atomic provider budgets,
sample caching, and a directly observed client-address limit. It deliberately deferred verified email,
proxy-aware addresses, workspace limits, concurrent-run admission, and a public-demo kill switch.

These controls must work locally without a paid provider, avoid retaining raw addresses, and remain
effective when workers or API instances run concurrently. CAPTCHA would add accessibility, privacy,
and vendor costs without evidence that it is needed.

## Decision

1. Better Auth requires email verification before password sign-in, and the upload boundary checks the
   verified flag independently in both Next.js and FastAPI. The short-lived JWT contains only the
   existing subject plus a boolean `email_verified` claim. Missing or non-boolean claims fail closed.
2. Email delivery is an internal authenticated HTTPS webhook contract implemented with the platform
   `fetch` API. Staging and production refuse to start authentication without an endpoint and bearer
   secret; no vendor account or SDK is selected here. Local and test environments may use a
   deterministic test-only verification fixture and never print verification links or tokens.
3. Authenticated API traffic consumes fixed-window per-client and per-workspace counters. PostgreSQL
   stores salted, namespaced SHA-256 hashes only. Trusted forwarded addresses are read only when the
   deployment explicitly enables the controlled-proxy setting; malformed values fall back to the
   directly observed peer. Expired hashed counters are pruned after a two-day operational window.
4. A PostgreSQL trigger serialises workspace run admission with a transaction-scoped advisory lock and
   rejects entry into `queued` or `running` when `maximum_concurrent_runs` is reached. This protects all
   present and future writers rather than one API path.
5. The public sample keeps its per-client limit and aggregate cache. Cache misses consume a shared UTC
   daily execution budget before compute begins. An environment kill switch rejects all sample and
   sample-export evaluation immediately. Cached requests do not spend the daily compute allowance.
6. The initial defaults are 120 private requests per client per minute, 300 per workspace per minute,
   three concurrent runs per workspace, and 500 uncached public-sample executions per UTC day. These
   are operating defaults, not entitlement promises, and remain environment configurable.
7. CAPTCHA is not added. Operators will revisit it only after privacy-safe traffic and abuse evidence
   shows that layered limits, verification, caching, budgets, and the kill switch are insufficient.

## Consequences

Upload access now depends on working verification delivery outside local development, but no paid
mail service is required to develop or test the boundary. Fixed windows may permit a boundary burst,
while the independent workspace and concurrency caps contain the resulting work. Forwarded client
addresses are safe only behind the controlled proxy; production network policy must prevent bypassing
that boundary. Rate buckets remain operational state and contain no raw address, email, or ticket data.

The public sample is deterministic and currently makes no model calls, so its daily budget measures
uncached executions rather than provider dollars. The existing provider gateway continues to enforce
actual run and workspace cost ceilings independently.

## Alternatives considered

- **Hosted CAPTCHA at launch:** rejected until measured abuse justifies its privacy, accessibility, and
  integration cost.
- **Redis or a hosted edge limiter:** deferred because PostgreSQL provides atomic durable counters at
  the expected beta scale without another account or billable dependency.
- **Application-only concurrent counters:** rejected because multiple workers and non-HTTP writers can
  race or bypass them.
- **Trust forwarded addresses unconditionally:** rejected because a direct client could spoof them.
- **Store raw addresses for investigations:** rejected as unnecessary personal data.
- **Select an email vendor now:** deferred until deployment approval and recurring-cost review; the
  internal contract keeps that choice replaceable.

## Specification alignment

This implements WP-7.2 and the abuse/cost protections supporting FR-039, FR-042,
[specification section 17.3](../spec.md#173-application-security), and the public-beta gate. It
introduces no CAPTCHA because the roadmap explicitly requires abuse data before doing so.

## Revisit trigger

Revisit when production topology can bypass the trusted proxy, rate-bucket contention becomes material,
multiple regions require a distributed clock, beta evidence shows coordinated abuse, the email adapter
is selected, or public-sample/model economics change.

## References

- [ADR-0001 authentication](0001-authentication.md)
- [ADR-0024 budget and sample admission](0024-budget-reservations-and-sample-admission.md)
- [Threat model](../security/threat-model.md)
