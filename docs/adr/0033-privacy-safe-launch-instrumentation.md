# ADR-0033: Privacy-safe launch instrumentation

- Status: Accepted
- Date: 2026-08-22
- Scope: WP-8.4

## Context

ResolveLab needs enough launch evidence to understand whether reviewers reach the sample result,
complete the private workflow, use the exports, delete data, and find the report useful. Ticket data
is sensitive and the product must not turn analytics into another customer-data store. ADR-0025
already forbids direct browser exporters and arbitrary telemetry attributes.

## Decision

1. Launch instrumentation uses one versioned cross-language contract with exactly eleven event names:
   sample started/completed, upload flow started/completed, run completed/failed, brief/n8n export,
   delete requested/completed, and usefulness rated.
2. Every event contains only `contract_version`, `event_name`, and a nullable `rating`. Rating is
   required only for `usefulness_rated` and is one of `yes`, `partly`, or `not_yet`. Unknown or extra
   fields are rejected in TypeScript and Python.
3. Browser events go only to a same-origin Next.js endpoint. That endpoint enforces the existing
   origin boundary, a 256-byte JSON limit, the exact contract, a three-second upstream deadline, and
   no-store responses before forwarding to the private API. The browser has no exporter credential.
4. The API rate-limits events by a salted hash of the observed client address. It retains neither the
   address nor the hash as telemetry and writes no event rows to PostgreSQL.
5. Accepted events increment `resolvelab.product.event.count` with only the closed event-name label
   and, when applicable, the closed usefulness-rating label. No user, account, workspace, run,
   dataset, filename, ticket, prompt, reply, evidence, PII count, URL, or session dimension exists.
6. Product-event delivery is best effort. A telemetry outage or rate limit never blocks a sample,
   upload, evaluation, export, deletion, or report. The usefulness control exposes sending, recorded,
   and retryable failure states without collecting free text.
7. Grafana visualises only aggregate event rates and usefulness totals. The application allowlist,
   Collector privacy processor, contract fixtures, and metric tests remain independent controls.

## Consequences

The launch funnel can answer bounded product questions without constructing visitor profiles or
retaining event-level data. Aggregate counters cannot measure unique users, cohorts, attribution,
session paths, or per-workspace conversion, and delivery can be lost during outages. Those limits are
intentional privacy and operating-cost trade-offs.

## Alternatives considered

- A third-party browser analytics SDK was rejected because it adds another processor, client-side
  code, identifiers, and data-retention policy for a small portfolio launch.
- A persistent event table was rejected because the current questions need aggregate counters only.
- User/session identifiers and raw IP labels were rejected because they create unnecessary tracking
  and cardinality.
- Free-form feedback was rejected because it could collect ticket content, personal data, or secrets.

## Specification alignment

This implements [WP-8.4](../roadmap.md#wp-84--launch-instrumentation) and the browser-analytics and
telemetry boundaries in [specification section 17](../spec.md#17-privacy-security-and-retention).
It narrows, rather than expands, the attribute surface accepted by ADR-0025.

## Revisit trigger

Revisit only if aggregate events cannot answer a validated public-beta product question. Any new
event, field, rating, persistent store, vendor, or correlation identifier requires a new privacy
review, tests, documented retention, and owner approval before production use.

## References

- [ADR-0025](0025-application-telemetry-boundary.md)
- [ADR-0031](0031-abuse-and-cost-admission.md)
- [OpenTelemetry metrics](https://opentelemetry.io/docs/concepts/signals/metrics/)
