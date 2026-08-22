# ADR-0012: Presidio redaction and safe-preview boundary

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-2.3

## Context

ReplyGauge must detect and replace configured PII, secrets, and tenant-specific identifiers before
ticket text can enter analysis. The detector must run locally without a paid model or a downloaded
language model, tests need a deterministic fake, and the product must never imply that automated
detection guarantees complete anonymisation.

## Decision

1. The worker package owns a provider-neutral `PrivacyService` interface and its Presidio adapter.
   FastAPI temporarily invokes this activity in-process under the M1–M4 allowance in ADR-0005; the
   interface becomes a Temporal activity without changing API or domain contracts in WP-5.1.
2. The initial Presidio adapter is model-free. Custom pattern recognisers cover person canaries,
   email, international phone, street address, IP address, payment identifiers, account identifiers,
   secret patterns, tenant canaries, and configurable company/product identifier shapes.
3. Every CSV cell is scanned. Replacements use explicit entity placeholders, and only the resulting
   redacted rows are stored in workspace-scoped PostgreSQL ticket records. Raw bytes remain solely in
   private object storage and bounded process memory.
4. The privacy response exposes only the dataset hash, detector version, aggregate entity counts, and
   at most three redacted body examples. It never exposes source text, filenames, recognition spans,
   or unmatched values.
5. A deterministic fake implements the same interface for API tests. Separate outbound-payload tests
   run the real Presidio adapter over every checked-in canary and fail if any canary survives.
6. The UI states that detection reduces risk but is not a guarantee. Redaction ends in
   `awaiting_approval`; it cannot start analysis, and WP-2.4 must add explicit approval and invalidation.

## Consequences

### Positive

- The privacy activity can move to a durable worker without coupling API contracts to Presidio types.
- Local development and CI need no model provider, NLP download, account, or paid service.
- Stored rows and screenshots can exercise the full synthetic canary set without retaining the
  original canary values downstream of the activity.

### Costs and risks

- Pattern recognisers cannot infer every name, organisation, or context-dependent identifier.
- Over-redaction and missed entities remain possible, so human approval is a mandatory state rather
  than optional UX copy.
- Presidio currently brings its language-processing dependency graph even though this detector does
  not download or execute a statistical language model.

## Alternatives considered

- **Load a general spaCy model:** deferred because it adds a large runtime/model pin without proving
  better performance on the documented support-ticket canaries.
- **Use regular expressions without Presidio:** rejected because Presidio supplies the intended
  recogniser and anonymisation boundary while allowing custom patterns.
- **Return source/redacted pairs for review:** rejected because source text must not cross the privacy
  response boundary.
- **Treat a clean scan as approval:** rejected because automated detection is not a guarantee.

## Specification alignment

This implements [FR-006 through FR-008](../spec.md#81-ingestion-and-privacy), the redacted-row location
in [ADR-0004](0004-data-location-and-retention.md), and the WP-2.3 acceptance criteria in the
[roadmap](../roadmap.md#wp-23--pii-and-secret-redaction).

## Revisit trigger

Revisit after measured false-positive/false-negative evaluation on an approved anonymised corpus,
before adding a language model, when tenant-specific recognisers become configurable, or when the
activity moves to Temporal.

## References

- [ADR-0004: Data location and retention](0004-data-location-and-retention.md)
- [ADR-0005: M1 orchestration](0005-m1-orchestration.md)
- [ADR-0011: Private upload and validation boundary](0011-private-upload-and-validation.md)
