# ADR-0004: Data location, retention, and deletion propagation

- Status: Accepted
- Date: 2026-08-17
- Scope: WP-0.2; implementation begins in WP-2.2 and WP-2.5

## Context

Uploads are sensitive even when users describe them as anonymised. ResolveLab needs SQL joins and workspace authorization across at most 5,000 ticket rows per public-beta dataset, while raw files and generated artifacts need private object storage and lifecycle deletion. The product must state exact default retention and explain how deletion propagates through backups.

## Decision

### Location and storage

- Production private data is confined to the EU deployment described by ADR-0002.
- Raw CSV bytes exist only in a private, encrypted, environment-specific R2 bucket prefix and the privacy worker's bounded temporary storage. They never enter PostgreSQL, logs, traces, analytics, previews, or model calls.
- Canonical **redacted ticket rows live in PostgreSQL** for the first release. Every row carries workspace and dataset ownership; database access and application queries enforce that scope.
- Large redacted artifacts, validation reports, and exports live in private R2 objects referenced by PostgreSQL metadata. Downloads use short-lived signed URLs.
- Separate buckets and databases are used for staging and production. Production content is never copied into local, CI, or general preview environments.

### Default retention

| Data class                                                               | Default and maximum behavior                                                                                               |
| ------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------- |
| Raw upload and privacy-worker temporary copy                             | Delete immediately after successful redaction; hard deadline 24 hours after upload, including failed or abandoned attempts |
| Redacted ticket rows, redacted artifacts, and detailed trace projections | Delete 7 days after creation unless the user selects an earlier time                                                       |
| Generated private exports                                                | Delete 7 days after creation or when the parent run is deleted, whichever comes first                                      |
| Aggregate report, run configuration, and aggregate metrics               | Delete 30 days after creation unless the user selects an earlier time                                                      |
| Synthetic fixture and shared sample report                               | May be retained indefinitely because it contains no user or session data; anonymous per-run state expires within 24 hours  |
| Content-free deletion/audit evidence                                     | Retain 365 days: opaque or hashed identifiers, event type, deadline, completion status, and timestamps only                |
| Authentication account and workspace metadata                            | Retain while the account exists; user deletion starts immediate revocation and completes primary deletion within 24 hours  |

Application deletion is the primary control. Object-store lifecycle rules and database expiry jobs are independent safety nets. A durable deadline record and overdue-deletion alert exist outside the object being deleted.

### Backup-erasure statement

Production database point-in-time restore history and service backups are configured for a maximum **7-day window**. User deletion removes primary rows and objects within the stated deadline; encrypted backup copies may remain inaccessible until that rolling seven-day window expires. If a backup is restored for incident recovery, tombstones and retention deadlines are replayed before normal service resumes so previously deleted data is not resurrected. Object versioning is disabled unless the deletion design is updated to remove every version.

The UI and privacy documentation must present this statement before upload and on deletion confirmation.

## Consequences

### Positive

- PostgreSQL provides transactional ownership, deterministic splitting, joins, pgvector, and deletion for the public-beta row limit.
- Raw bytes have one narrow storage path and a short, measurable deletion deadline.
- Exact windows can be implemented as tests, lifecycle rules, cleanup jobs, and alerts.
- Backup lag is disclosed instead of making an impossible instant-erasure claim.

### Costs and risks

- Redacted ticket text remains sensitive and requires row-scoped authorization, encryption, careful backups, and outbound scanning.
- Deletion spans PostgreSQL, objects, temporary disks, reports, trace projections, and provider retention; partial failure needs durable retry and operator visibility.
- A seven-day restore window limits recovery from older application mistakes.
- The 365-day audit record must remain content-free and cannot become a shadow activity log.

## Alternatives considered

- **Encrypted Parquet/columnar objects for redacted rows:** may reduce database storage at high volume, but complicates row authorization, joins, incremental deletion, and pgvector at the current 5,000-row limit.
- **Store all content in PostgreSQL:** simplifies transactions but makes raw-file isolation and artifact lifecycle management less clear.
- **Store every derived row only as objects:** weakens relational constraints, workspace filtering, idempotency records, and query ergonomics.
- **Longer default retention:** could improve convenience but contradicts data minimization for a pre-production evaluator.
- **Immediate backup erasure claim:** rejected because rolling managed backups cannot reliably offer it.

## Specification alignment

This decision makes the trust boundaries in [section 10.3](../spec.md#103-trust-boundaries) and retention defaults in [section 17.2](../spec.md#172-retention-defaults) executable. The seven-day backup window supplies the exact expiry the specification intentionally left open. It introduces no specification deviation.

## Revisit trigger

Revisit if the row limit grows beyond 5,000, PostgreSQL storage or deletion performance breaches its budget, a customer requires a different jurisdiction or restore window, R2 changes lifecycle/version semantics, or a managed provider cannot prove the selected deletion behavior before WP-7.4.

## References

- [Cloudflare R2 data location and jurisdictions](https://developers.cloudflare.com/r2/reference/data-location/)
- [Cloudflare R2 lifecycle rules](https://developers.cloudflare.com/r2/buckets/object-lifecycles/)
- [Neon restore window](https://neon.com/docs/introduction/branch-restore)
- [PostgreSQL row security policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
