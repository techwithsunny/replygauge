# ADR-0020: Deterministic draft decision policy

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-4.3

## Context

The typed model gateway can return a valid draft contract, but its decision and confidence fields
cannot by themselves establish whether a reply is safe. ReplyGauge must independently verify active
citations, enforce mandatory-review risks, and explain abstention without presenting raw model
self-confidence as a probability.

## Decision

1. Draft evaluation selects a validation/test ticket and retrieves evidence only from train tickets
   in the same workspace, dataset, and discovered category.
2. A provider-neutral generator uses the governed `evidence_reply` gateway operation. The default
   local implementation remains the deterministic, account-free provider.
3. Policy version `1.0.0` recomputes four visible components: supported-claim coverage, lexical
   evidence consistency, deterministic citation validation, and mandatory-risk penalty. The weighted
   result is labelled a rubric score, never a calibrated probability.
4. Security, privacy, billing dispute, refund, legal, safety, ownership, identity, and sensitive-data
   flags always override a high rubric score and route to human review.
5. Unsupported drafts are discarded and routed to review. Missing-evidence outcomes return
   `insufficient_evidence` with no draft. These are intentional abstentions, not generation errors.
6. Provider-supplied citation metadata is not trusted. Returned citations are reconstructed from the
   active evidence pack so deleted or out-of-pack evidence cannot appear in a decision.
7. Decisions and their policy/model identifiers are persisted under workspace row-level security and
   cascade with dataset deletion.

## Consequences

The safety decision is reproducible and inspectable even when a future external provider is used.
The initial lexical rubric is deliberately conservative and cannot prove semantic entailment; the
held-out evaluator in WP-4.4 will measure its behaviour and expose directional or unavailable states
where the dataset cannot support a stronger claim.

## Alternatives considered

- **Trust the model decision and confidence:** rejected because self-assessment is not calibrated
  evidence and cannot override product policy.
- **Return unsupported drafts with a warning:** rejected because it can present fabrication as a
  usable answer.
- **Treat abstention as an API failure:** rejected because human review and insufficient evidence are
  expected product outcomes.
- **Add a semantic judge to the decision gate:** deferred to WP-4.4 so deterministic rules remain an
  independent control.

## Specification alignment

This implements FR-017 and FR-020 through FR-023 and satisfies WP-4.3 without adding a production
provider or paid dependency.

## Revisit trigger

Revisit after held-out calibration data exists or when approved knowledge-document ingestion can
support a stronger deterministic entailment check.

## References

- [WP-4.3](../roadmap.md#wp-43--draft-abstain-and-review-decisions)
- [ADR-0018](0018-governed-model-gateway.md)
- [ADR-0019](0019-train-only-evidence-citations.md)
