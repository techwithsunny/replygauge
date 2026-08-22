# ADR-0028: Disabled n8n template boundary

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-6.2

## Context

ReplyGauge must export a useful n8n workflow without presenting generated automation as deployment
ready. The artifact needs visible routing, evidence, approval, and error branches while remaining safe
to import into a clean n8n instance.

## Decision

1. The generator renders a versioned JSON template using only identifiers, thresholds, and the
   category key from the typed aggregate results contract.
2. A closed node-type allowlist permits Manual Trigger, Edit Fields, If, No Operation, and Sticky Note
   nodes. Network, credential, webhook, schedule, code-execution, and active outbound node types are
   excluded.
3. The first execution node is Manual Trigger and the workflow is always inactive. The example ticket
   is explicitly synthetic and contains an idempotency-key expression.
4. Redaction, evidence retrieval, draft generation, and human approval remain labelled placeholders.
   Sticky notes identify required environment-variable names and warn that private configuration and
   review are mandatory; no values, URLs, credential IDs, or instance metadata are included.
5. The generator rejects missing branches, unresolved template tokens, non-allowlisted nodes,
   additional trigger types, credentials, URLs, webhook markers, schedules, and cron markers.
6. CI uses the immutable multi-platform manifest digest
   `sha256:5dcddc592d31f3a2b5e778097c161fe7d7e323dbd852a4b64a9be5931fd20fc0`
   for n8n 2.33.1. It imports and exports the workflow in a clean, network-disabled container, then
   verifies the round trip against the repository contract fixture.

## Consequences

The artifact is demonstrably importable and communicates the intended workflow without containing a
live integration. Users must still configure and review every placeholder in their own private n8n
instance before a pilot.

## Alternatives considered

- HTTP Request nodes containing disabled example URLs were rejected because endpoint-like values make
  accidental activation and secret insertion more likely.
- A live Wait or form node was rejected because it introduces webhook or instance-specific behavior;
  the human-approval boundary is represented as a labelled no-operation placeholder.
- A Code node was rejected because the required template can be represented declaratively and does
  not need an executable scripting surface.
- Tag-only container pinning was rejected because tags can move without a repository change.

## Specification alignment

This implements specification section 16 and WP-6.2. The deliberate placeholder representation still
shows every required stage and branch while enforcing the specification's stronger inactive,
credential-free, endpoint-free, and manual-only export rules.

## Revisit trigger

Revisit for an n8n security advisory affecting 2.33.1, when a node version changes, when the import
round trip fails, or when product evidence justifies an additional supported target.

## References

- [ADR-0007](0007-n8n-export-version.md)
- [ADR-0015](0015-public-sample-safety-boundary.md)
- [ADR-0027](0027-deterministic-markdown-brief.md)
