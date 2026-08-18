# ADR-0017: Typed workflow-candidate generation

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-3.3

## Context

ResolveLab must turn category scores into inspectable workflow recommendations without allowing
untrusted generated JSON into the domain database. Every treatment needs operational detail and
counterarguments. WP-4.1 owns external model dispatch, so this packet also needs an account-free
default that preserves the future provider boundary.

## Decision

1. A `WorkflowProposalProvider` returns untrusted JSON for one scored category. The domain validates
   that payload against the shared, strict `WorkflowCandidate` contract before persistence.
2. Candidate identity must match the deterministic generation ID, category ID, and generator version.
   A malformed schema or mismatched identity rejects the complete generation; no partial candidate
   set is written.
3. Version `1.0.0` deterministically assigns routing, enrichment, draft-reply,
   auto-resolution-candidate, or human-only treatment from visible opportunity components. Mandatory
   review always produces `human_only`.
4. Every candidate records reasons for and against automation, thresholds, typed evidence needs,
   input and output fields, timeout, error path, and human-approval gates.
5. The default provider is local and deterministic. It makes no model call and executes no support
   action. The model gateway can later implement the same provider port after privacy, schema, budget,
   and retry controls exist.
6. Candidate-generation runs are persisted separately from durable evaluation runs during M3. Their
   deterministic ID populates the existing contract's `run_id`; WP-5.1 will bind the same domain
   candidate to the durable Temporal evaluation-run lifecycle.

## Consequences

The recommendation layer is reproducible, reviewable, and protected by a single validation boundary.
The deterministic policy is a proposal heuristic, not a production decision rule. Generation is
atomic, but the temporary M3 run identity remains distinct from the full evaluation-run record until
durable orchestration is implemented.

## Alternatives considered

- **Persist provider JSON first and validate later:** rejected because invalid output could enter the
  source-of-truth database.
- **Generate only a summary and treatment:** rejected because reviewers need executable-shape steps,
  evidence requirements, failure behavior, and gates.
- **Call an external model now:** rejected because the model gateway and its privacy controls belong
  to WP-4.1.
- **Create a queued evaluation run for every design proposal:** rejected because M3 has no durable run
  orchestration and a queued record would imply work that cannot yet resume or cancel.

## Specification alignment

This implements FR-016, FR-017, and WP-3.3 while preserving the provider boundary required by the
target architecture.

## Revisit trigger

Revisit when WP-4.1 supplies a governed model-backed provider and when WP-5.1 makes candidate
generation an activity within the durable evaluation workflow.

## References

- [WP-3.3](../roadmap.md#wp-33--workflow-candidate-generator)
- [ADR-0016](0016-opportunity-scoring-policy.md)
- [Model gateway contract](../spec.md#14-model-gateway-contract)
