# ADR-0014: Retention enforcement and deletion evidence

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-2.5

## Context

ADR-0004 sets immediate raw-upload deletion after redaction, a 24-hour hard deadline for every other
path, seven-day redacted-data retention, and content-free deletion evidence. ADR-0005 requires those
obligations to survive application-process failure before the full Temporal adapter exists. WP-2.5
must make both decisions executable locally without introducing a cloud account or another queue.

## Decision

1. The API deletes the raw S3-compatible object immediately after redacted rows and their bounded
   privacy preview have been persisted. Privacy approval is rejected until `raw_deleted_at` exists.
2. Failed privacy processing also attempts immediate deletion. If either path cannot delete the
   object, the request returns a content-free safe error and leaves the original durable deadline for
   retry.
3. Every dataset has database-owned raw and redacted-data deadlines. The worker polls due obligations,
   performs idempotent object deletion, expires redacted rows, records stable failure codes, and emits
   content-free overdue evidence. It never loads ticket text for a raw-deletion sweep.
4. User deletion first performs idempotent object removal, then transactionally deletes redacted
   rows, tombstones dataset content, and creates a content-free audit event. The API returns a receipt
   that distinguishes primary deletion from the rolling seven-day backup-erasure window.
5. Audit evidence may contain opaque identifiers, deadlines, status, event type, and timestamps only.
   Raw text, redacted text, filenames, exceptions, and object-store responses are prohibited.
6. The local worker uses the development database owner to discover cross-workspace obligations.
   Production requires a dedicated least-privilege service role with explicit permission to select and
   update due retention records across workspaces; end-user API roles remain constrained by row-level
   security.

## Consequences

The application can prove immediate success-path deletion and recover failed, abandoned, and expired
obligations independently of the request process. User deletion has a clear receipt and does not make
an inaccurate instant-backup-erasure claim. The polling loop is intentionally small, but it adds a
production service-role requirement and does not replace Temporal for evaluation orchestration.

## Alternatives considered

- **Object-store lifecycle only:** rejected because it cannot provide application-visible deadlines,
  prompt success-path deletion, retry state, or deletion evidence.
- **Request-process retry loop:** rejected because a restart would erase the obligation.
- **Add a queue before Temporal:** rejected because the database already owns the deadline and an
  interim queue would add another production dependency.
- **Hard-delete every dataset record:** rejected because ADR-0004 requires content-free deletion
  evidence and replayable tombstones.

## Specification alignment

This implements the storage and retention boundaries in the specification, WP-2.5, ADR-0004, and the
temporary durability boundary in ADR-0005. Generated exports and trace projections do not exist yet;
their future deletion must attach to the same dataset tombstone and deadline model.

## Revisit trigger

Revisit with WP-5.1 when Temporal owns durable workflow cancellation and cleanup activities, and again
before deployment when the managed database role, R2 lifecycle configuration, backup window,
dead-letter alert, and restore-tombstone replay are verified.

## References

- [ADR-0004](0004-data-location-and-retention.md)
- [ADR-0005](0005-m1-orchestration.md)
- [WP-2.5](../roadmap.md#wp-25--retention-and-deletion)
