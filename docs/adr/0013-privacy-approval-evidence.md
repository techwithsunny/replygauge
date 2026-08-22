# ADR-0013: Hash-bound privacy approval and invalidation

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-2.4

## Context

Automated redaction cannot authorize analysis by itself. ReplyGauge needs evidence that a specific
authenticated user reviewed the current mapping and redacted preview, accepted residual detector
risk, and approved the exact source and detector result. Approval must become stale automatically if
any material input changes.

## Decision

1. Privacy approval requires three literal confirmations: the canonical mapping was reviewed, the
   redacted examples and aggregate counts were reviewed, and residual detector risk is understood.
2. The API derives the approver from the verified authentication subject. It never accepts an actor
   identifier from the request body.
3. Approval is recorded only while validation is valid and privacy status is `awaiting_approval`.
   Evidence binds approval time, actor, dataset SHA-256, canonical-mapping SHA-256, and redaction
   version.
4. The same evidence is written to a workspace-scoped audit event without ticket text, filenames,
   prompts, entity spans, or source values.
5. Revalidation compares the new source hash and mapping with the prior values. A change, or an
   invalid result, clears the privacy scan and approval evidence, returns the dataset to `pending`,
   and removes the now-stale redacted ticket rows.
6. A stale, missing, repeated, or otherwise unresolved approval request returns one safe conflict
   response. Cross-workspace access remains indistinguishable from a missing dataset.

## Consequences

### Positive

- Analysis can depend on one explicit `approved` state backed by reproducible evidence.
- Mapping or object replacement cannot silently reuse a prior human decision.
- Audit evidence answers who approved what and when without retaining raw support text.

### Costs and risks

- Users must repeat redaction and approval after any mapping correction, even if the textual change
  appears minor.
- Approval does not make raw retention safe; WP-2.5 remains a hard prerequisite for non-synthetic use.
- Multi-member roles and delegated approvers are deferred; the current owner workspace has one role.

## Alternatives considered

- **Store a boolean only:** rejected because it cannot prove which evidence was approved.
- **Accept the approver in JSON:** rejected because actor identity must come from authentication.
- **Keep approval after mapping-only changes:** rejected because a mapping controls which values enter
  later evaluation fields.
- **Invalidate without deleting redacted rows:** rejected because stale derived data could be consumed
  accidentally by later work packets.

## Specification alignment

This implements [FR-009 and FR-010](../spec.md#81-ingestion-and-privacy), the audit-event data model in
[section 12](../spec.md#12-data-model), and the WP-2.4 acceptance criteria in the
[roadmap](../roadmap.md#wp-24--privacy-approval-gate).

## Revisit trigger

Revisit when workspaces add roles or multiple members, when approval policy becomes configurable, or
when audit-event export and long-term retention are implemented.

## References

- [ADR-0010: Authentication schema and workspace enforcement](0010-auth-schema-and-workspace-enforcement.md)
- [ADR-0011: Private upload and validation boundary](0011-private-upload-and-validation.md)
- [ADR-0012: Presidio redaction and safe-preview boundary](0012-presidio-redaction-boundary.md)
