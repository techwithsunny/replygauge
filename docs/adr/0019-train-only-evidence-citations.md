# ADR-0019: Train-only evidence retrieval and citation checks

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-4.2

## Context

ReplyGauge must ground future draft replies without letting held-out answers leak into retrieval or
allowing a draft to cite deleted, cross-category, cross-dataset, or otherwise unselected evidence.
The upload contract currently supplies redacted historical replies/resolutions and knowledge
reference identifiers, but it does not ingest full knowledge-base documents.

## Decision

1. Evidence queries are validation/test tickets already assigned to a frozen discovered category.
   Retrievable historical replies, resolutions, and knowledge references come only from train tickets
   in that same workspace, dataset, and category.
2. Retrieval version `lexical-train-evidence-v1` uses deterministic TF-IDF cosine ranking. This is an
   inspectable account-free baseline, not semantic relevance or measured answer quality.
3. Evidence IDs bind dataset, category, source type, a SHA-256 source identifier, and the redacted
   content hash. Responses expose only a stable opaque source label; knowledge-reference identifiers
   are never used as database keys or telemetry attributes.
4. An evidence pack stores only the selected evidence IDs, rank, relevance score, and bounded redacted
   excerpts. The complete redacted source remains private, workspace-scoped, and deletion-cascades
   with the dataset.
5. Citation verification resolves evidence against the active pack at check time. Deleted items,
   another pack's items, and a pack outside the route's dataset are invalid even if their identifier
   shape is valid.
6. Factual claims require at least one active evidence ID. A deterministic lexical-coverage check
   flags statements whose material terms are not sufficiently present in cited evidence. Explicit
   proposed clarifications remain a separate non-factual status.
7. Knowledge references are evidence of an allowed source identifier only. Until full approved
   knowledge content is supplied, they must not be treated as support for facts absent from that
   identifier.

## Consequences

Held-out evaluation can retrieve reproducible, inspectable training evidence without leakage. Draft
claims can be audited against stable IDs, and deletion or scope changes invalidate citations. Lexical
support checks catch obvious unsupported statements but cannot establish entailment; WP-4.3 must
still abstain on low coverage and WP-4.4 must measure unsupported-claim rate.

## Alternatives considered

- **Retrieve from all ticket splits:** rejected because historical resolutions on validation/test
  tickets would leak target answers into draft generation.
- **Use raw knowledge-reference strings as evidence IDs:** rejected because identifiers may contain
  private information and are not stable across content changes.
- **Treat any citation as support:** rejected because a valid ID can still point to irrelevant text.
- **Add a model-based entailment judge now:** rejected because deterministic checks are required where
  possible and model-judge evaluation belongs to WP-4.4.

## Specification alignment

This implements FR-018, FR-019, and WP-4.2 while preserving FR-024's held-out boundary and the data
deletion requirements.

## Revisit trigger

Revisit when approved knowledge-document ingestion exists, when WP-4.3 builds claim-aware drafting,
or when held-out regression data justifies a stronger deterministic entailment check.

## References

- [WP-4.2](../roadmap.md#wp-42--evidence-retrieval-and-citations)
- [ADR-0015](0015-category-discovery-baseline.md)
- [ADR-0018](0018-governed-model-gateway.md)
