# ADR-0015: Train-only category-discovery baseline

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-3.1

## Context

ResolveLab must discover repetitive categories without letting validation or test tickets shape the
taxonomy later evaluated against them. It also needs provider-neutral embeddings, deterministic local
development without a paid model account, cache identity, stability evidence, inspectable names, and
representative redacted evidence. WP-4.1 owns the model gateway, so WP-3.1 cannot route an external
embedding call around that future boundary.

## Decision

1. A recorded seed and redacted source-ticket identifier deterministically assign tickets to a
   70/15/15 train/validation/test split. The split is stratified by historical category when supplied;
   unlabelled tickets form one deterministic group. A generated internal identifier is the fallback
   when no source identifier exists.
2. The `EmbeddingProvider` interface owns feature generation. Its initial adapter is a deterministic,
   account-free, 256-dimensional hashing-vectorizer configuration named
   `local-hashing-256-v1`. It is a lexical feature embedding, not a claim of semantic-model quality.
3. Embeddings are cached in pgvector by workspace, dataset, redacted-text SHA-256, and provider
   version. Cache rows contain no raw text and expire or delete with the dataset.
4. Candidate cluster counts and centroids are selected from train vectors only. The train silhouette
   score chooses the cluster count; agreement between two seeded K-means fits supplies a reproducible
   global adjusted-Rand diagnostic and a best-match Jaccard score for each cluster.
5. A category with fewer than five train examples (or two percent of train, whichever is larger), or
   per-cluster stability below 0.60, is named as `Other` and marked for human review.
6. Naming version `tfidf-historical-v1` uses a train-only historical-label majority of at least 60
   percent when one exists; otherwise it uses train-only TF-IDF terms. Historical labels remain visible
   beside discovered names and never become hidden ground truth.
7. Validation and test vectors are assigned to frozen train centroids only after discovery, naming,
   stability disposition, and representative examples are fixed. Representative evidence is selected
   only from redacted train tickets nearest the centroid.
8. Analysis IDs bind the workspace-scoped dataset ID and hash, split seed, pipeline version,
   embedding version, and naming version. A repeated request returns the immutable persisted result.

## Consequences

The complete local pipeline is deterministic, inspectable, free to run, and testable for holdout
leakage. It preserves a narrow provider port and exact cache invalidation identity. Lexical hashing is
less semantically capable than a production embedding model, and the single global stability score is
conservative; both limitations remain visible rather than being presented as measured model quality.

## Alternatives considered

- **External embeddings in WP-3.1:** rejected because they would require an account, cost, outbound
  privacy enforcement, and the model gateway before its roadmap packet.
- **Use historical categories as the discovered taxonomy:** rejected because supplied labels must
  remain comparison evidence, not silently replace discovery.
- **Fit on all tickets:** rejected because it leaks held-out information into the taxonomy.
- **Cache across workspaces by hash:** rejected because cross-tenant cache behavior can reveal text
  equality and complicates deletion.
- **Model-generated category names:** deferred until the provider gateway can enforce schema, budget,
  privacy scanning, version history, and failure handling.

## Specification alignment

This implements FR-011 through FR-014 and WP-3.1 while preserving FR-024's held-out boundary. The
local adapter is a sequencing choice behind the specified provider-neutral interface, not a change to
the production model-gateway target.

## Revisit trigger

Revisit after WP-4.1 establishes the provider gateway, when benchmark results justify semantic
embeddings, when category stability needs per-cluster bootstrap diagnostics, or before public beta if
the local baseline cannot meet the golden-dataset category gate.

## References

- [WP-3.1](../roadmap.md#wp-31--embedding-and-category-pipeline)
- [ADR-0003](0003-model-provider-and-gateway.md)
- [ADR-0014](0014-retention-enforcement-and-deletion.md)
