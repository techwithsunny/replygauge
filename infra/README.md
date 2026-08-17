# Local infrastructure

`compose.yaml` is the reproducible WP-0.1 development environment. It starts:

- PostgreSQL 17 with pgvector enabled by the first migration;
- Temporal's official embedded development server and UI;
- LocalStack's S3 emulator with a private local bucket;
- an OpenTelemetry Collector with local debug export only;
- the web, API, and idle worker containers.

The fixed PostgreSQL password in `compose.yaml` is intentionally local-only and is not valid for any external environment. Production secrets must come from the deployment platform's secret manager.

Temporal uses its embedded SQLite persistence in WP-0.1. Selecting the M1 runner and the production Temporal Cloud topology is explicitly deferred to WP-0.2; the worker does not register workflows yet.

LocalStack replaces MinIO because MinIO's upstream repository and maintained binary distribution were archived in 2026. LocalStack is a local test dependency only. The application will use an internal S3-compatible interface before Cloudflare R2 is introduced.

The collector does not receive application telemetry yet. Instrumentation and redaction controls are scheduled for WP-5.4; production export is intentionally absent from this configuration.
