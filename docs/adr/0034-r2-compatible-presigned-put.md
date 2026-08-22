# ADR-0034: R2-compatible presigned PUT upload boundary

- Status: Accepted
- Date: 2026-08-22
- Scope: deployment readiness; supersedes the POST-specific parts of ADR-0011 and ADR-0032

## Context

ReplyGauge sends raw CSV bytes directly from the browser to private object storage so neither the
Next.js server nor FastAPI proxies ticket content. ADR-0011 selected an S3 signed POST policy because
it can constrain object key, media type, byte range, and expiry at the storage boundary. ADR-0032
retained that contract for the budget deployment.

Cloudflare R2 is still the preferred private external store because its free tier fits the portfolio
budget and it supports an EU jurisdiction. Its S3-compatible presigned URL surface supports `PUT`,
but does not support HTML-form `POST`. Keeping the old contract would therefore require a different
billable provider or prevent the selected production topology from supporting private uploads.

## Decision

1. The authenticated API returns upload contract `1.1.0`: an opaque five-minute URL, the literal
   method `PUT`, and the sole required browser header `Content-Type: text/csv`. Form fields and client
   filenames are not returned or accepted.
2. The object-storage adapter uses the pinned MinIO client's provider-neutral
   `presigned_put_object` operation. Provider SDK types remain inside that adapter, and the browser
   transport accepts only HTTPS URLs outside local `localhost`/`127.0.0.1` development.
3. The database row and hard raw-deletion deadline are committed before signing. The URL binds the
   private bucket, opaque workspace/dataset key, operation, and expiry. Because a presigned PUT has no
   POST-policy byte-range condition, verified-email admission, request limits, the 10 MB declaration,
   a five-minute lifetime, and bucket lifecycle remain required abuse controls.
4. FastAPI independently checks observed size and stored media type before reading any bytes. A size
   or media-type mismatch is deleted immediately and recorded as a raw-deletion event; deletion
   failure returns a safe retryable error and remains covered by the deadline sweeper.
5. Production R2 uses two private EU-jurisdiction buckets with separate least-privilege credentials:
   one for application objects and one for encrypted database backups. Application-bucket CORS allows
   only the exact production origin, `PUT`, and `Content-Type`; the backup bucket has no browser CORS.
6. Private uploads remain release-gated until an actual R2 staging smoke proves presign, browser CORS,
   stored metadata, immediate mismatch deletion, privacy processing, and lifecycle deletion. Local
   MinIO continues as the deterministic S3-compatible adapter.

## Consequences

### Positive

- The direct-upload privacy boundary works with the preferred zero-baseline-cost R2 deployment.
- Raw CSV bytes still bypass the web and API processes, and storage credentials never reach the
  browser.
- The browser contract is smaller and closed: one method, one header, one object, and one expiry.
- Rejected stored objects are removed before parsing rather than waiting for the deadline sweeper.

### Costs and risks

- Storage cannot reject an oversized body from a POST policy before it lands. Layered admission,
  immediate observed-size deletion, five-minute URLs, and lifecycle cleanup limit this exposure.
- Presigned URLs are bearer capabilities and can be reused until expiry. They must never enter logs,
  telemetry, screenshots, analytics, or referrers.
- Local MinIO compatibility does not prove R2 behavior; the external staging smoke is a production
  release gate.

## Alternatives considered

- **Keep signed POST and use AWS S3:** technically compatible, but introduces a billable account and
  more variable cost when a no-baseline-cost supported path is available.
- **Proxy uploads through FastAPI or Next.js:** rejected because additional application processes,
  logs, memory, and failure paths would observe raw ticket bytes.
- **Put a Cloudflare Worker in the upload body path:** could enforce request length before R2, but
  expands the raw-data trust boundary and operating surface. Revisit only if measured abuse defeats
  the current controls.
- **Keep POST against R2:** rejected because R2 explicitly does not support presigned HTML-form POST.

## Specification alignment

This preserves the direct private-object upload, observed limits, raw deadline, and signed URL misuse
controls required by [FR-002 through FR-005](../spec.md#81-ingestion-and-privacy), specification
[section 17.3](../spec.md#173-application-security), and the
[WP-2.2 acceptance criteria](../roadmap.md#wp-22--signed-upload-and-file-validation). It changes the
provider-specific signing mechanism without changing the product's S3-compatible storage boundary.

## Revisit trigger

Revisit if the R2 staging smoke fails, upload abuse creates material temporary-storage cost, the file
limit increases, R2 adds policy-constrained POST, or a production requirement needs immutable
single-use upload capabilities.

## References

- [Cloudflare R2 presigned URLs](https://developers.cloudflare.com/r2/api/s3/presigned-urls/)
- [Cloudflare R2 S3 API compatibility](https://developers.cloudflare.com/r2/api/s3/api/)
- [Cloudflare R2 CORS](https://developers.cloudflare.com/r2/buckets/cors/)
- [Cloudflare R2 data location](https://developers.cloudflare.com/r2/reference/data-location/)
- [ADR-0011: Private upload and validation](0011-private-upload-and-validation.md)
- [ADR-0032: Budget deployment and operations](0032-deployment-and-operations.md)
