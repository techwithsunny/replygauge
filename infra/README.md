# Local infrastructure

`compose.yaml` is the reproducible local development environment. It starts:

- PostgreSQL 17 with pgvector, Better Auth's isolated `auth` schema, and ReplyGauge's
  workspace-owned `application` schema;
- Temporal's official embedded development server and UI;
- Silo (a MinIO fork), an S3-compatible server with a private local bucket;
- an OpenTelemetry Collector with local debug export only;
- the web, API, and Temporal worker containers.

The fixed PostgreSQL password in `compose.yaml` is intentionally local-only and is not valid for any external environment. Production secrets must come from the deployment platform's secret manager.

`postgres-migrate` is a one-shot Compose service. It serialises migration decisions, applies the
ordered SQL files in `infra/postgres/migrations`, records each filename and SHA-256 checksum in
`public.schema_migrations`, rejects drift, and safely advances an existing local volume. The
`postgres-restore-drill` test-profile service restores a disposable dump, verifies pgvector and every
migration checksum, then removes the drill database. Better Auth owns migration `0002` and the
`auth` schema; ReplyGauge owns
migration `0003` and the `application` schema. [ADR-0010](../docs/adr/0010-auth-schema-and-workspace-enforcement.md)
defines the authorization and production-role boundaries.

The test-profile `postgres-e2e-migrate` service prepares a separate `resolvelab_e2e` database with
the same migrations. Playwright uses only that database and a public, non-production fixture key;
browser tests therefore cannot overwrite development identities or signing keys. It shares only the
local private Silo bucket, uses opaque workspace-scoped object keys, and Compose removes test objects
with its volumes in CI.

Temporal uses its embedded SQLite persistence locally. The worker registers the identifier-only
`EvaluateDatasetWorkflow`, owns the Presidio privacy boundary, and runs the independent retention
sweep selected in ADR-0005. PostgreSQL owns versioned activity claims, immutable result references,
normalized billable usage, redacted dead letters, raw-object deadlines, seven-day redacted-row expiry,
content-free overdue evidence, and atomic model-cost reservations. Workspace-scoped transaction locks
prevent parallel calls from exceeding a run budget or daily quota, and a database trigger atomically
caps queued/running evaluations per workspace. The public sample cache contains aggregate synthetic
reports only; its rate-limit table stores salted client/workspace hashes rather than raw identifiers
and also backs the daily sample-execution ceiling. Unique constraints prevent a Temporal retry from
repeating a completed logical mutation or charge.
[ADR-0022](../docs/adr/0022-temporal-workflow-boundary.md),
[ADR-0023](../docs/adr/0023-idempotency-and-dead-letters.md), and
[ADR-0024](../docs/adr/0024-budget-reservations-and-sample-admission.md), and
[ADR-0031](../docs/adr/0031-abuse-and-cost-admission.md) define these boundaries.
Production must
run cross-workspace worker duties with a dedicated least-privilege service role rather than the local
PostgreSQL superuser.

WP-3.1 stores dataset-scoped, versioned 256-dimensional local feature embeddings in pgvector and
persists category-analysis configuration, stability, normalized category rows, representative ticket
identifiers, and train/validation/test assignments. Mapping invalidation, retention expiry, and user
deletion remove these derived rows with the parent dataset. The cache never stores raw text and is not
shared across workspaces.

Local object storage is [Silo](https://github.com/pgsty/silo), a community-maintained MinIO fork that replaced the official images after they were withdrawn. It is pinned by digest and is a local/disposable-test dependency only. It requires no cloud account, external service, or paid licence. Its bucket is explicitly private, and local CORS permits only the normal web origin and the isolated browser-test origin. Presigned browser PUTs expire after five minutes and bind one opaque object key; the API independently enforces observed content type and size and immediately deletes mismatches. It is never deployed. Production uses private Cloudflare R2 EU-jurisdiction application and backup buckets; [ADR-0034](../docs/adr/0034-r2-compatible-presigned-put.md) records the upload and staging gates, while [ADR-0032](../docs/adr/0032-deployment-and-operations.md) records the budget topology.

The web server, API, and worker send OTLP/HTTP to the Collector. Its local debug exporter is
account-free and content-free; an attributes processor deletes common credential, URL, connection,
and raw-exception fields as a second safety layer. Applications enforce the narrower allowlist in
code before spans or metrics are created. [ADR-0006](../docs/adr/0006-telemetry-backend.md) and
[ADR-0025](../docs/adr/0025-application-telemetry-boundary.md) define the pipeline and implemented
privacy contract. Production export and credentials remain intentionally absent from local Compose.
The production Collector config, resource-capped Hostinger Compose topology, disposable synthetic
staging overlay, environment contract, dashboard, alert expressions, and recovery/smoke scripts live
under `infra/otel-collector`, `infra/deployment`, `infra/observability`, and `infra/postgres`. They do
not create, configure, or deploy an external resource. Follow
[`docs/operations/deployment.md`](../docs/operations/deployment.md) only after the owner approves the
current provider costs and account boundaries.

The email-only Worker under `infra/cloudflare/privacy-email-worker` preserves the existing
`privacy@replygauge.app` forwarding route and adds one fixed acknowledgement without reading or
storing message content. It has no HTTP route and must not be activated until the owner approves the
Cloudflare resource and routing-rule change. [ADR-0037](../docs/adr/0037-privacy-inbox-auto-reply.md)
defines its privacy and failure boundaries.
