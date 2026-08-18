# ADR-0023: Transactional activity idempotency and redacted dead letters

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-5.2

## Context

Temporal provides at-least-once activity execution. A worker can commit a provider response or object
mutation and then disappear before acknowledging completion, so the same activity can run again.
Retry safety cannot depend on an in-memory cache or a deterministic result ID alone: database
uniqueness must prevent duplicate mutations and duplicate billable usage. Exhausted failures also need
operator-visible evidence without persisting ticket text or exception messages.

## Decision

1. Compute every activity key as
   `sha256(run_id + activity_name + canonical_input_hash + implementation_version)`, with explicit
   separators and a canonical JSON input hash. Inputs contain identifiers and version metadata only.
2. Insert or lock an `activity_executions` row before invoking the domain stage. A workspace-scoped
   unique idempotency key and a second unique logical-input constraint are the database authority.
3. Lease a claimed row for 15 minutes. An active duplicate receives a retryable
   `ActivityAlreadyRunning` error; an expired lease or recorded failed attempt can be reclaimed. A
   completed retry returns its immutable result reference without invoking the delegate again.
4. Commit the successful result reference and optional normalized `activity_usage_records` row in one
   transaction. Usage is unique by activity execution and by workspace request fingerprint. Provider
   payloads, prompts, and responses are never stored in these tables.
5. Record failed attempts with a safe error-class identifier, never `str(exception)`. Once the
   configured retry limit is reached, insert one `dead_letter_items` row with an allowlisted context of
   run, dataset, configuration, activity, input-hash, idempotency-key, and implementation-version
   identifiers.
6. A required terminal failure sets the run to `failed`. The optional n8n-template stage returns a
   warning reference and sets `completed_with_warnings`, allowing retention cleanup to continue.
7. Create an immutable `created` audit event for each dead letter and reserve audited `retry`,
   `dismiss`, and `superseded` actions for the operator workflow. All new tables use workspace RLS and
   cascade with the owning run/workspace.
8. Wrap the Temporal stage executor with this repository. Domain computation stays provider-neutral
   and unaware of PostgreSQL or Temporal types.

## Consequences

### Positive

- A retry after commit returns one logical result and records one normalized charge.
- Concurrent or overlapping activity attempts cannot both own the same mutation.
- Terminal failures have durable, workspace-scoped evidence and a correct run state.
- Deliberately injected private text in an exception is absent from dead-letter storage.

### Costs and risks

- Activity implementations must choose an implementation version whenever behavior changes.
- A crashed worker can delay reclaim until the lease expires; heartbeats and Temporal timeouts remain
  the primary fast recovery path.
- The local development database role is broad; production requires a least-privilege worker role.
- Operator action endpoints and UI are not exposed in this packet, although the audited persistence
  contract is ready for them.

## Alternatives considered

- **Rely only on Temporal activity IDs:** rejected because a domain side effect can commit before the
  activity completion reaches Temporal.
- **Insert usage after activity completion:** rejected because a crash between result and usage writes
  would break cost reconciliation.
- **Persist exception messages:** rejected because provider or library errors can echo ticket text,
  prompts, filenames, or credentials.
- **Use an in-memory lock:** rejected because it cannot coordinate multiple workers or survive restart.

## Specification alignment

This implements idempotency and dead-letter behavior in [sections 11.2 and 11.3](../spec.md#112-idempotency),
the run states in [FR-037 through FR-041](../spec.md#8-functional-requirements), and WP-5.2. It
introduces no specification deviation.

## Revisit trigger

Revisit the lease duration after production latency data exists, when one activity legitimately emits
multiple billable provider records, when operator retry APIs are implemented, or if a stage becomes a
child workflow.

## References

- [Temporal activity idempotency guidance](https://docs.temporal.io/activity-definition#idempotency)
- [PostgreSQL unique constraints](https://www.postgresql.org/docs/current/ddl-constraints.html#DDL-CONSTRAINTS-UNIQUE-CONSTRAINTS)
- [PostgreSQL explicit locking](https://www.postgresql.org/docs/current/explicit-locking.html)
