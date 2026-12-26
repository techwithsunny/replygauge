# Audit log review

- Review scope: WP-7.1
- Reviewed: 2026-08-18
- Storage: `application.audit_events`, workspace-scoped with forced PostgreSQL RLS

## Event coverage

| Event                            | Actor                                 | Evidence allowed                                    | Status                                                       |
| -------------------------------- | ------------------------------------- | --------------------------------------------------- | ------------------------------------------------------------ |
| `upload.created`                 | authenticated opaque user ID          | content type, declared bytes, raw-deletion deadline | Implemented in the upload transaction                        |
| `raw.deleted`                    | privacy activity or retention sweeper | reason/status only                                  | Implemented                                                  |
| `raw.deleted_overdue`            | retention sweeper                     | status and overdue flag only                        | Implemented                                                  |
| `privacy.approved`               | authenticated opaque user ID          | dataset hash, mapping hash, redaction version       | Implemented in the approval transaction                      |
| `ai_consent.granted`             | authenticated opaque user ID          | provider and wording version                        | Implemented in the consent transaction                       |
| `ai_consent.withdrawn`           | authenticated opaque user ID          | provider and the wording version withdrawn          | Implemented in the withdrawal transaction                    |
| `retention.expired`              | retention sweeper                     | retention outcome only                              | Implemented                                                  |
| `dataset.deleted`                | authenticated opaque user ID          | completion status and primary-storage scope         | Implemented in the deletion transaction                      |
| run start/cancel                 | authenticated opaque user ID          | IDs, version and state only                         | Required when private run mutation endpoints are implemented |
| private export generated/deleted | authenticated opaque user ID          | export ID/type/checksum/expiry only                 | Required when private export persistence is implemented      |

The anonymous sample and its ephemeral exports are not workspace resources and are not written to
the private audit table. They produce aggregate operational metrics only.

## Review findings

- Audit rows are inserted in the same database transaction as upload creation, privacy approval, and
  primary database deletion. Deterministic IDs make repeated lifecycle calls idempotent.
- Every read/write policy is scoped to `resolvelab.workspace_id`; the application also supplies an
  explicit workspace predicate.
- Database constraints require a bounded, control-character-free actor ID, a structured event type,
  and JSON-object evidence. Top-level fields shaped like ticket text, prompts, provider responses,
  secrets, PII, or filenames are rejected.
- Evidence values remain a code-review responsibility. Event writers use a closed set of hashes,
  counts, versions, states, reasons, and timestamps; arbitrary request bodies and exception messages
  are prohibited.
- Since migration 0021 a database trigger refuses to change an audit row, or to delete one younger
  than 365 days. Deleting a whole account still removes its rows.
- Dataset deletion is a soft deletion, so its audit evidence remains available. Full workspace/user
  deletion may cascade audit rows as part of the owner's deletion request and documented retention
  policy.
- Production database roles are not provisioned in this repository yet. WP-7.4 must verify that the
  runtime role cannot bypass forced RLS and that operator access and audit export are least-privilege.

## Verification

`services/api/tests/test_security_postgres.py` proves that upload creation records one event across an
idempotent retry and that prohibited private-text-shaped evidence is rejected by PostgreSQL. The
cross-workspace suite separately proves non-enumeration at the API boundary.

## Reviewer checklist for new events

1. Add the event in the same transaction as the state change.
2. Use an opaque actor ID and workspace/resource IDs; never store email addresses or names.
3. Allowlist exact evidence keys and keep values to hashes, versions, counts, timestamps, states, or
   safe reason codes.
4. Prove idempotency and workspace isolation in the same PR.
5. Add the event to this matrix and to deletion/retention propagation tests.
