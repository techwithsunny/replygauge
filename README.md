# ResolveLab

ResolveLab is an AI support-automation evaluator. It is designed to help a support team find repetitive work, propose bounded automation, test drafts on held-out tickets, and understand projected quality, deflection, cost, latency, and human-review rates before operating on a live help desk.

This is a normal standalone software project. It runs from this repository with Docker Compose and is intended for conventional cloud infrastructure under its own domain.

> **Current baseline — WP-1.4:** the product shell, deterministic synthetic sample runner, and responsive results dashboard are available. A real-browser test now covers the sample CTA, visible progress, completed evidence, and all aggregate trace steps at desktop and mobile viewports. Uploads, authentication, PII processing, model calls, and production business workflows remain deliberately absent.

## Why it exists

Convincing AI replies are not the same as safe automation. ResolveLab's product direction is to make the evidence and trade-offs inspectable:

- evaluate on deterministic held-out data rather than demo examples;
- cite evidence and abstain when evidence is insufficient;
- route risky or low-confidence cases to human review;
- label metrics as measured, estimated, heuristic, or unavailable;
- expose retries, timeouts, cost, and failure states without exposing private text.

The authoritative documents are [`docs/spec.md`](docs/spec.md) and [`docs/roadmap.md`](docs/roadmap.md). Work proceeds one packet at a time under the rules in [`AGENTS.md`](AGENTS.md).

## Repository map

| Path                 | Responsibility                                                          |
| -------------------- | ----------------------------------------------------------------------- |
| `apps/web`           | Next.js product shell, sample results dashboard, and web health route   |
| `services/api`       | FastAPI application/evaluation API and dependency readiness             |
| `services/worker`    | Python worker process; intentionally idle until workflow implementation |
| `packages/contracts` | TypeScript/Python wire contracts, validators, and state transitions     |
| `infra`              | Local PostgreSQL migration, S3 setup, and OpenTelemetry configuration   |
| `fixtures`           | Synthetic contract fixtures and reproducible 300-ticket sample data     |
| `docs/adr`           | Accepted decisions, specification alignment, and revisit triggers       |

## Prerequisites

- Docker Desktop or a compatible Docker Engine with Compose v2
- Git
- Optional for host-native quality checks: Node.js 24.18.1, pnpm 11.22.0, Python 3.13.14, and uv 0.12.0

No paid service, cloud account, model API, or private dataset is required.

## Start locally

From the repository root:

```bash
docker compose up --build
```

The initial image download and builds can take several minutes. Compose waits for PostgreSQL, Temporal, and S3 readiness before starting the API, then waits for the API before starting the web app.

| Service       | Local address                        | Purpose                         |
| ------------- | ------------------------------------ | ------------------------------- |
| Web           | <http://localhost:3000>              | Product shell and sample report |
| API docs      | <http://localhost:8000/api/docs>     | FastAPI OpenAPI UI              |
| API liveness  | <http://localhost:8000/health/live>  | Process-only health             |
| API readiness | <http://localhost:8000/health/ready> | Redacted dependency state       |
| Temporal UI   | <http://localhost:8233>              | Embedded local Temporal service |
| Local S3      | <http://localhost:9000>              | MinIO S3 endpoint               |
| MinIO console | <http://localhost:9001>              | Local object-store console      |

Run the reproducible sample evaluation with:

```bash
curl --request POST http://localhost:8000/api/v1/sample/runs \
  --header 'content-type: application/json' \
  --data '{}'
```

The response contains no ticket text. Latency is a deterministic estimate, cost is measured at zero model calls, and deflection and human-review rates are explicitly marked as estimates.

Stop the stack without deleting local volumes:

```bash
docker compose down
```

Port overrides can be set in an ignored `.env` file; names and empty examples are documented in [`.env.example`](.env.example). The Compose defaults are isolated development values and must never be reused outside local development.

## Quality commands

Install locked dependencies for host-native checks:

```bash
pnpm install --frozen-lockfile
uv sync --frozen --all-packages
```

Then run the same commands as CI:

```bash
pnpm run format:check
pnpm run lint
pnpm run typecheck
pnpm run test
pnpm run test:integration
pnpm run compose:config
```

Install the pinned Playwright Chromium build once, then run the first end-to-end journey:

```bash
pnpm --filter @resolvelab/web exec playwright install chromium
pnpm run test:e2e
```

The test starts or reuses local API and web development servers, checks visible product outcomes and
all seven trace steps, and attaches full-page screenshots for the 1440px desktop and 360px mobile
projects. Local browser artifacts are written under ignored `artifacts/playwright/`; CI retains them
for 14 days for pull-request review.

Regenerate the checked-in synthetic product fixture with:

```bash
pnpm run fixtures:generate
```

The test suite verifies byte-for-byte reproduction, exact category counts, canonical schema validity, and every fake PII/secret canary location.

Use `pnpm run format` to apply JavaScript/TypeScript and Python formatting. CI installs only from `pnpm-lock.yaml` and `uv.lock`.

## Local architecture

```mermaid
flowchart LR
    Browser["Browser"] --> Web["Next.js web"]
    Web --> API["FastAPI service"]
    API --> Postgres[("PostgreSQL + pgvector")]
    API --> S3["MinIO S3"]
    API --> Temporal["Temporal dev server"]
    Temporal --> Worker["Idle worker scaffold"]
    Web -. "future OTLP" .-> Collector["OpenTelemetry Collector"]
    API -. "future OTLP" .-> Collector
    Worker -. "future OTLP" .-> Collector
```

Temporal uses the official embedded SQLite-backed development server; it is not yet executing ResolveLab workflows. PostgreSQL starts independently with pgvector enabled for future application state. [ADR-0005](docs/adr/0005-m1-orchestration.md) selects a temporary in-process M1 runner behind an application-owned port and preserves Temporal as the pre-public-beta durability target.

MinIO is pinned to its final community release and used only as the account-free local S3 service. Its archived upstream distribution makes it unsuitable for production; production remains targeted at Cloudflare R2 through an internal S3-compatible boundary. [ADR-0002](docs/adr/0002-hosting-and-environments.md) and [ADR-0004](docs/adr/0004-data-location-and-retention.md) define that boundary and its revisit conditions.

## Security, privacy, and failure boundaries

- Only synthetic data belongs in the repository, tests, fixtures, screenshots, or logs.
- `.env` files, uploads, provider responses, reports, and common credential formats are ignored.
- Health responses expose stable component names and `available`/`unavailable` only—never hosts, ports, credentials, exceptions, or payloads.
- The worker exposes liveness but registers no workflow, calls no provider, and processes no ticket data yet.
- The OpenTelemetry Collector exports to its local debug output only. Applications are not instrumented yet; redacted correlated instrumentation is WP-5.4.
- Durable retries, activity timeouts, idempotency, cancellation, budgets, and dead-letter handling are specified but intentionally not claimed as implemented. They are delivered and tested in M5.

See [`infra/README.md`](infra/README.md) for local-infrastructure boundaries. Before upload work begins, M2 must implement validation, redaction approval, deletion, retention, and isolation together.

## Production direction

The deployment targets and alternatives are recorded in [ADR-0002](docs/adr/0002-hosting-and-environments.md). They remain design targets, not provisioned resources. No account, paid plan, domain, or API may be created without explicit owner approval and an expected-cost review.

## Project status and licence

WP-1.4 verifies the complete synthetic sample journey in Chromium at desktop and mobile viewports. The test follows the visible CTA through the progress state, completed report, mandatory-review register, and seven-step trace, then captures review screenshots. Empty, loading, partial, and failed states avoid presenting unavailable evidence as zero. The report does not claim production accuracy or make any paid model call.

No open-source licence has been selected. All rights are reserved until the owner explicitly chooses one. The repository must remain private until its privacy, security, documentation, and release gates pass.
