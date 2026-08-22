# ADR-0029: Ephemeral public-sample export review flow

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-6.3

## Context

ReplyGauge must let a user preview and download the Markdown brief and disabled n8n template while
keeping warnings, integrity metadata, expiry, and setup steps visible. The public synthetic sample
does not need private object storage and must not imply that generated files are durable deployments.

## Decision

1. Public-sample export endpoints wrap generated content in a closed delivery contract containing the
   export and run IDs, type, version, filename, content type, SHA-256 checksum, creation time, expiry,
   mandatory-review flag, warnings, setup instructions, and content.
2. Each preview expires fifteen minutes after generation. Public-sample artifacts are returned
   directly and are not persisted to PostgreSQL or object storage; preparing again creates a fresh
   review window.
3. The web application validates the exact response shape and matching run ID before displaying or
   downloading content. Unknown fields, mismatched content types, invalid checksums, invalid
   timestamps, and unreviewed responses fail closed.
4. The results page uses a review-first sequence: choose a format, prepare a preview, inspect
   warnings/content/checksum/expiry/setup instructions, then explicitly download.
5. Download controls disable after expiry, no file downloads automatically, and errors state that the
   synthetic sample data remains unchanged.
6. The browser creates the reviewed file locally from the validated response. No credentials,
   endpoints, raw ticket text, or user upload data enter the public-sample export flow.

## Consequences

The sample provides a trustworthy end-to-end export experience without provisioning storage or
creating retained public artifacts. Authenticated exports of private evaluation data will still need
the specification's workspace-owned `exports` records, encrypted private object storage, signed
downloads, deletion propagation, and audit events before production deployment.

## Alternatives considered

- Automatic download was rejected because it bypasses warnings and review.
- Persisting public synthetic artifacts in MinIO was rejected because it adds lifecycle state without
  user value and obscures the stronger ephemeral boundary.
- A checksum shown only after download was rejected because users need integrity metadata during
  review.
- Treating a disabled n8n template as ready to deploy was rejected; the UX preserves its placeholder
  status and private-instance setup steps.

## Specification alignment

This implements WP-6.3 for the account-free synthetic sample and completes the M6 demonstrable user
outcome. The authenticated production export lifecycle remains a release-gated implementation item,
not a completed claim.

## Revisit trigger

Revisit when private run-result exports are implemented, when signed object downloads are added, or
when export retention and audit-event policies change.

## References

- [ADR-0003](0003-data-classification-and-retention.md)
- [ADR-0027](0027-deterministic-markdown-brief.md)
- [ADR-0028](0028-disabled-n8n-template-boundary.md)
