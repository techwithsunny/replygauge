# ADR-0011: Private upload and validation boundary

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-2.2

> Superseded in part by [ADR-0034](0034-r2-compatible-presigned-put.md), which replaces the
> POST-specific transport with an R2-compatible presigned PUT while retaining this record's privacy,
> validation, and deletion boundaries.

## Context

ResolveLab must accept a support export without routing its body through the Next.js application,
exposing storage credentials, or weakening workspace isolation. Structural validation must reject
unsupported files deterministically without copying filenames or row content into logs, telemetry,
or report payloads. Raw-object cleanup is not optional even when later processing never starts.

## Decision

1. The authenticated web server requests a five-minute S3 POST policy from FastAPI, then the browser
   sends the CSV directly to private S3-compatible storage. Provider SDK types remain inside the
   object-storage adapter.
2. FastAPI derives an opaque object key from verified workspace and dataset identifiers. Client
   filenames are neither accepted by the API nor used in object keys.
3. The database row and its raw deletion deadline are committed before a signed form is returned.
   Repeated requests with the same workspace-scoped idempotency key return the same dataset intent;
   a changed declaration conflicts.
4. The signed policy constrains the exact key, `text/csv`, declared byte ceiling, and expiry. The API
   independently checks observed storage size and content type before reading at most 10 MB through
   the internal endpoint.
5. Deterministic validation checks UTF-8, shape, row and column limits, maximum cell length, required
   canonical mapping, identifier uniqueness, malformed-row tolerance, and formula-like cells. Its
   response contains only headers, counts, hash, mapping, and stable finding codes/messages.
6. Local MinIO remains private and permits browser POSTs only from the normal local web origin and
   the isolated browser-test origin. Production keeps the same application-owned interface while
   targeting private Cloudflare R2.
7. WP-2.2 is synthetic-only. It records but does not yet enforce the 24-hour deletion deadline.
   WP-2.3 through WP-2.5 must add redaction, approval, immediate deletion, and the independent sweeper
   before real anonymised exports are permitted.

## Consequences

### Positive

- The web tier handles identity and intent but never receives raw CSV bytes.
- Storage constraints are enforced twice: by the signed policy and by observed-value checks.
- Safe validation results can be rendered and tested without retaining ticket values in product
  responses or browser artifacts.
- The raw deletion obligation exists even if the browser disconnects after upload.

### Costs and risks

- Direct browser upload requires a narrowly configured CORS origin per environment.
- CSV parsing and validation consume bounded worker memory; the 10 MB and 5,000-row ceilings are
  therefore security controls, not only product limits.
- A recorded deadline is not sufficient enforcement. Until WP-2.5 ships, the UI must continue to
  prohibit real customer data and clearly state that deletion enforcement is incomplete.

## Alternatives considered

- **Proxy bytes through Next.js or FastAPI:** rejected because it expands the number of processes,
  logs, and failure paths that can observe raw ticket text.
- **Use client filenames as object keys:** rejected because names can carry customer or internal
  information and create enumeration or collision risks.
- **Trust only the signed policy:** rejected because stored metadata and actual bytes must be checked
  again before processing.
- **Parse and return sample rows during validation:** rejected because previews belong after the
  redaction boundary in WP-2.3.

## Specification alignment

This implements the signed-upload, validation, mapping, formula-injection, private-storage, and safe
report requirements in [FR-002 through FR-005](../spec.md#81-ingestion-and-privacy), plus the WP-2.2
acceptance criteria in the [roadmap](../roadmap.md#wp-22--signed-upload-and-file-validation). It
preserves the raw-object retention decision in [ADR-0004](0004-data-location-and-retention.md) and the
durable deletion obligation in [ADR-0005](0005-m1-orchestration.md).

## Revisit trigger

Revisit if production storage cannot support an equivalent policy-constrained POST, if limits change
after measured memory/load tests, or before permitting non-synthetic uploads.

## References

- [ADR-0004: Data location and retention](0004-data-location-and-retention.md)
- [ADR-0005: M1 orchestration](0005-m1-orchestration.md)
- [ADR-0010: Authentication schema and workspace enforcement](0010-auth-schema-and-workspace-enforcement.md)
