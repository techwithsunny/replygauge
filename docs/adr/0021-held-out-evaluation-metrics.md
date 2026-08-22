# ADR-0021: Reproducible held-out evaluation metrics

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-4.4

## Context

ReplyGauge must compare a proposed workflow with a no-automation baseline without leaking train or
validation evidence into test results, overstating small datasets, or allowing a model to be the
only judge of its own output.

## Decision

1. The evaluator accepts test-split tickets only and rejects any case whose evidence provenance is
   not train-only.
2. Routing quality uses historical labels when present: accuracy, macro F1, per-class precision and
   recall, and the complete confusion grid are returned together.
3. Reply rules report evidence coverage, unsupported-claim rate, task completion, abstention, and
   human-review rate. A separately configured judge adapter complements deterministic rules; the
   account-free local default is a deterministic token-overlap diagnostic.
4. A warning is mandatory when the judge configuration identifier matches a generation
   configuration identifier.
5. Threshold sweeps are derived from persisted draft decisions. They never dispatch new model
   calls, and expose automation coverage, quality among selected tickets, projected deflection, and
   human-review rate.
6. Projected deflection is `eligible correct-enough held-out tickets / all held-out tickets` and is
   never labelled actual deflection. Cost-per-projected-resolution is unavailable when the
   denominator is zero.
7. Samples below 30 are directional. Missing labels or reply references produce unavailable metrics
   with null values rather than numeric stand-ins.
8. The immutable evaluation identity includes dataset hash, split seed, taxonomy, workflow,
   decision, judge, and threshold configuration plus the test-ticket and decision identifiers.
9. Results are stored under workspace row-level security as a complete immutable report plus scalar
   metric rows for later reporting.

## Consequences

Baseline and candidate results are reproducible and the UI can recalculate threshold trade-offs
without paid calls. The initial deterministic judge is intentionally conservative and lexical; it
is useful for tests and transparent diagnostics but not proof of semantic correctness. A future
production judge can use the existing provider-neutral gateway adapter after explicit provider and
budget approval.

## Alternatives considered

- **Evaluate validation tickets:** rejected because validation may influence threshold selection.
- **Use only a model judge:** rejected because it removes an independent deterministic control.
- **Report zero for missing metrics:** rejected because zero implies a measurement was made.
- **Treat automation coverage as deflection:** rejected because coverage can include incorrect
  selected cases.

## Specification alignment

This implements FR-024 through FR-031 and the metric definitions in section 9 without adding a paid
provider or production dependency.

## Revisit trigger

Revisit the measured-sample floor and task-completion rubric after a reviewed labelled evaluation
set exists.

## References

- [WP-4.4](../roadmap.md#wp-44--held-out-evaluator)
- [ADR-0020](0020-deterministic-draft-decision-policy.md)
