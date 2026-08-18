# Local infrastructure

`compose.yaml` is the reproducible local development environment. It starts:

- PostgreSQL 17 with pgvector, Better Auth's isolated `auth` schema, and ResolveLab's
  workspace-owned `application` schema;
- Temporal's official embedded development server and UI;
- MinIO's S3-compatible server with a private local bucket;
- an OpenTelemetry Collector with local debug export only;
- the web, API, and idle worker containers.

The fixed PostgreSQL password in `compose.yaml` is intentionally local-only and is not valid for any external environment. Production secrets must come from the deployment platform's secret manager.

`postgres-migrate` is a one-shot Compose service. It applies the ordered SQL files in
`infra/postgres/migrations`, records each filename in `public.schema_migrations`, and safely advances
an existing local volume. Better Auth owns migration `0002` and the `auth` schema; ResolveLab owns
migration `0003` and the `application` schema. [ADR-0010](../docs/adr/0010-auth-schema-and-workspace-enforcement.md)
defines the authorization and production-role boundaries.

The test-profile `postgres-e2e-migrate` service prepares a separate `resolvelab_e2e` database with
the same migrations. Playwright uses only that database and a public, non-production fixture key;
browser tests therefore cannot overwrite development identities or signing keys. It shares only the
local private MinIO bucket, uses opaque workspace-scoped object keys, and Compose removes test objects
with its volumes in CI.

Temporal uses its embedded SQLite persistence locally. [ADR-0005](../docs/adr/0005-m1-orchestration.md) selects an in-process implementation of the application orchestration port through M4 and retains Temporal as the durable pre-public-beta target. The worker does not register Temporal workflows yet; its package owns the Presidio privacy activity, and FastAPI invokes that activity through the temporary in-process port. It also runs the independent retention sweep selected in ADR-0005. PostgreSQL is the durable source for raw-object deadlines, seven-day redacted-row expiry, retries, and content-free overdue evidence; MinIO deletion is idempotent. Production must run the sweeper with a dedicated least-privilege cross-workspace service role rather than the local PostgreSQL superuser.

WP-3.1 stores dataset-scoped, versioned 256-dimensional local feature embeddings in pgvector and
persists category-analysis configuration, stability, normalized category rows, representative ticket
identifiers, and train/validation/test assignments. Mapping invalidation, retention expiry, and user
deletion remove these derived rows with the parent dataset. The cache never stores raw text and is not
shared across workspaces.

MinIO is pinned to its final community release and is a local test dependency only. It requires no cloud account, external service, or paid licence. Its bucket is explicitly private, and local CORS permits only the normal web origin and the isolated browser-test origin. Signed browser POSTs expire after five minutes and constrain key, content type, and declared size. Its archived distribution makes it unsuitable for deployment. Maintained broader emulators and storage servers add licensing, configuration, or operational surface without improving the current behavior under test, so the local pin remains until object behavior expands. The application must use the S3-compatible boundary in [ADR-0004](../docs/adr/0004-data-location-and-retention.md); Cloudflare R2 remains the production target.

The collector does not receive application telemetry yet. [ADR-0006](../docs/adr/0006-telemetry-backend.md) defines the OTLP, attribute-allowlist, and Grafana Cloud boundary for WP-5.4; production export and credentials are intentionally absent from this configuration.
