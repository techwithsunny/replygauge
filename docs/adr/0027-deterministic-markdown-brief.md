# ADR-0027: Deterministic aggregate-only implementation brief

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-6.1

## Context

ResolveLab must turn evaluation results into a useful Markdown implementation brief while preserving
reproducibility and the product's privacy boundary. The first export milestone does not yet include
persisted artifacts, download controls, or automation-platform templates.

## Decision

1. A pure renderer accepts the typed aggregate `SampleEvaluationReport` and emits byte-stable UTF-8
   Markdown plus a SHA-256 checksum.
2. The brief contains an identifier ledger for the run, dataset, split seed, code revision, prompt,
   model, threshold, workflow, fixture, methodology, and template versions.
3. Metric rows reproduce the results contract's value, unit, status, sample size, definition version,
   and formula without recalculation or presentation-layer substitution.
4. Report-derived strings are escaped before insertion into prose or tables so future model-derived
   labels cannot introduce active Markdown.
5. The renderer accepts no ticket collection and the export contract fixes
   `contains_ticket_examples` to `false`. WP-6.1 exports aggregate results only, so it cannot expose raw
   or redacted ticket excerpts.
6. The account-free sample endpoint reuses deterministic sample admission and returns the in-memory
   artifact. Persistence, private downloads, expiry, preview UX, and checksum verification belong to
   WP-6.3.

## Consequences

The brief is reviewable, reproducible, and directly auditable against the results API. Deferring
storage keeps this packet small, but the artifact is not yet a managed downloadable export.

## Alternatives considered

- Rendering from UI display strings was rejected because it could silently diverge from the API.
- Asking a model to write the brief was rejected because it would add cost, nondeterminism, and an
  unnecessary data-egress surface.
- Including synthetic ticket examples was rejected because aggregate evidence is sufficient for this
  milestone and a content-free export is the stronger default.
- Persisting artifacts in this packet was rejected because lifecycle controls are explicitly scoped to
  WP-6.3.

## Specification alignment

This implements FR-032, FR-033, and WP-6.1. It produces the required recommendation, method,
categories, workflow, metrics, limitations, reliability controls, rollout plan, risk register, and
configuration identifiers while maintaining the redacted-example boundary.

## Revisit trigger

Revisit when a new results-contract version is introduced, when redacted examples are approved for an
export type, or when WP-6.3 adds artifact persistence and download lifecycle controls.

## References

- [ADR-0003](0003-data-classification-and-retention.md)
- [ADR-0015](0015-public-sample-safety-boundary.md)
- [ADR-0021](0021-held-out-evaluation-metrics.md)
