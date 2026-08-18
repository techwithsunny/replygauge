# ADR-0016: Train-only opportunity-scoring policy

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-3.2

## Context

ResolveLab must rank automation opportunities without turning a high-volume category into a safety
recommendation or leaking held-out evaluation tickets into the proposal. The score also needs to be
inspectable: users must see its inputs, weights, status, formula, and sample size rather than receive an
opaque confidence number.

## Decision

1. Opportunity scoring version `opportunity-scoring-v1` uses train tickets only. Validation and test
   assignments do not influence rank, component values, risk flags, or score explanations.
2. The versioned JSON configuration defines positive weights for volume, repeatability, resolution
   consistency, evidence coverage, estimated effort, and value. Risk is a separate penalty because a
   high risk score must lower, not raise, the opportunity score.
3. Volume is train share relative to a configured full-score share. Repeatability is the bounded
   cluster-stability diagnostic. Resolution consistency is lexical overlap with the train-resolution
   medoid. Evidence coverage is the share of train tickets containing a historical reply, resolution,
   or knowledge reference. Estimated effort is a directional ease score. Value is train volume times
   median observed resolution minutes, normalised within the analysis.
4. Security, billing disputes, refunds, legal threats, safety, account ownership, identity, sensitive
   data, and unstable categories require human review. Mandatory review caps the final score at 0.19
   even when volume or value is high.
5. Ties are ordered deterministically by category name and identifier. A persisted scoring result is
   identified by the category-analysis ID and a hash of the complete scoring configuration.
6. Component statuses remain `heuristic`, `directional`, or `unavailable`. These values are not
   measured production outcomes and the API states that limitation.

## Consequences

The first ranking is reproducible, account-free, resistant to holdout leakage, and explicit about its
assumptions. Lexical resolution similarity and estimated effort are deliberately modest baselines;
they must not be presented as calibrated automation quality. Later held-out evaluation can replace or
qualify observed-quality inputs without mutating this version.

## Alternatives considered

- **Score on all tickets:** rejected because workflow proposals would then be shaped by their test set.
- **Let value offset risk:** rejected because consequential support categories need a policy gate, not
  a sufficiently large business case.
- **Use a model-generated opportunity score:** rejected because it would be opaque, non-deterministic,
  and premature before the model gateway and regression evaluator.
- **Treat missing evidence as zero measured quality:** rejected; the component stays unavailable and
  contributes a conservative zero to this heuristic version.

## Specification alignment

This implements FR-014 through FR-017 and WP-3.2 while preserving FR-024's held-out boundary and the
metric-status rules in section 9.

## Revisit trigger

Revisit after WP-4.4 produces held-out quality, cost, and human-review measurements, or when labelled
pilot data can justify calibrated component transformations.

## References

- [WP-3.2](../roadmap.md#wp-32--opportunity-scoring)
- [ADR-0015](0015-category-discovery-baseline.md)
- [Evaluation metrics](../spec.md#9-metric-definitions)
