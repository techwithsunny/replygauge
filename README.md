# ReplyGauge

ReplyGauge is an AI support-automation evaluator. It is designed to help a support team find repetitive work, propose bounded automation, test drafts on held-out tickets, and understand projected quality, deflection, cost, latency, and human-review rates before operating on a live help desk.

This is a normal standalone software project. It runs from this repository with Docker Compose and is intended for conventional cloud infrastructure under its own domain.

> **Current baseline — WP-8.5:** the complete synthetic evaluation and guided public demo run locally
> with durable workflow, budget, failure, telemetry, privacy, security, abuse, accessibility, and
> performance controls. The ReplyGauge launch packet adds numeric email verification, explicit
> cookie choices, and consent-gated aggregate events without user/session identifiers or report
> content. The
> [engineering case study](docs/case-study.md) and [portfolio evidence pack](docs/evidence/README.md)
> link claims to reproducible evidence. The application is live at <https://replygauge.app> on a
> dedicated VPS with private R2 buckets.

## Why it exists

Convincing AI replies are not the same as safe automation. ReplyGauge's product direction is to make the evidence and trade-offs inspectable:

- evaluate on deterministic held-out data rather than demo examples;
- cite evidence and abstain when evidence is insufficient;
- route risky or low-confidence cases to human review;
- label metrics as measured, estimated, heuristic, or unavailable;
- expose retries, timeouts, cost, and failure states without exposing private text.

The authoritative documents are [`docs/spec.md`](docs/spec.md) and [`docs/roadmap.md`](docs/roadmap.md). Work proceeds one packet at a time under the rules in [`AGENTS.md`](AGENTS.md).

[Engineering case study](docs/case-study.md) · [Evaluation methodology](apps/web/src/app/methodology/page.tsx) · [Threat model](docs/security/threat-model.md) · [Operations runbooks](docs/operations/README.md)

[Portfolio evidence pack](docs/evidence/README.md) · [Contribution guide](CONTRIBUTING.md)

## Repository map

| Path                 | Responsibility                                                          |
| -------------------- | ----------------------------------------------------------------------- |
| `apps/web`           | Next.js product shell, sample dashboard, and self-hosted authentication |
| `services/api`       | FastAPI evaluation API, JWT verification, and workspace authorization   |
| `services/worker`    | Python privacy, retention, embedding, and category-analysis activities  |
| `packages/contracts` | TypeScript/Python wire contracts, validators, and state transitions     |
| `infra`              | Local PostgreSQL migration, S3 setup, and OpenTelemetry configuration   |
| `fixtures`           | Synthetic contract fixtures and reproducible 300-ticket sample data     |
| `docs/adr`           | Accepted decisions, specification alignment, and revisit triggers       |
| `docs/security`      | Threat model, trust-boundary review, and audit-log evidence             |
| `docs/operations`    | Deployment, rollback, recovery, incident, and outage runbooks           |
| `docs/case-study.md` | Public engineering narrative with a versioned evidence ledger           |
| `docs/evidence`      | Reproducible video, diagrams, screenshots, brief, and regression proof  |

## Prerequisites

- Docker Desktop or a compatible Docker Engine with Compose v2
- Git
- Optional for host-native quality checks: Node.js 24.24.0, pnpm 11.22.0, Python 3.13.14, and uv 0.12.0

No paid service, cloud account, model API, or private dataset is required.

## Start locally

From the repository root:

```bash
cp .env.example .env
openssl rand -base64 48
```

Paste the generated value after `BETTER_AUTH_SECRET=` in the ignored `.env` file, then start the
stack:

```bash
docker compose up --build
```

The initial image download and builds can take several minutes. Compose applies tracked PostgreSQL
migrations, waits for Temporal and S3 readiness, starts the API, and then starts the web app. No cloud
identity service or paid account is used. Uploads require a verified email; production-like delivery
sends a six-digit, five-minute challenge through the HTTPS endpoint documented in
[`.env.example`](.env.example). The browser suite exercises the complete signup flow against an
isolated local email sink: it submits a deliberately wrong code, retrieves the generated code for a
synthetic `@example.test` address, verifies it, and signs in. It never calls a real email provider or
bypasses verification in the database.

The production verification adapter sends an authenticated transactional-email `POST`, must return a
2xx response within eight seconds, and must never log the bearer secret, recipient, or one-time code.
The approved production transport is Resend's HTTPS API with a sending-only key scoped to
`auth.replygauge.app`. The domain is verified, TLS is enforced, and open/click tracking is disabled.
The remaining email release gate is a successful signup and OTP verification on the deployed
`replygauge.app` origin.

| Service       | Local address                        | Purpose                             |
| ------------- | ------------------------------------ | ----------------------------------- |
| Web           | <http://localhost:3000>              | Public sample and private workspace |
| API docs      | <http://localhost:8000/api/docs>     | FastAPI OpenAPI UI                  |
| API liveness  | <http://localhost:8000/health/live>  | Process-only health                 |
| API readiness | <http://localhost:8000/health/ready> | Redacted dependency state           |
| Temporal UI   | <http://localhost:8233>              | Embedded local Temporal service     |
| Local S3      | <http://localhost:9000>              | Silo (MinIO fork) S3 endpoint       |
| Silo console  | <http://localhost:9001>              | Local object-store console          |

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
pnpm run test:recovery
pnpm run compose:config
pnpm run test:security
pnpm run test:accessibility
pnpm run test:performance
```

Install the pinned Playwright Chromium build once, then run the first end-to-end journey:

```bash
pnpm --filter @resolvelab/web exec playwright install chromium
docker compose up --detach postgres postgres-e2e-migrate object-store object-store-init
docker compose wait postgres-e2e-migrate
docker compose wait object-store-init
pnpm run test:e2e
```

The tests start or reuse local API and web development servers, check the anonymous sample, private
account/workspace, and synthetic upload/validation journeys, verify repeat sign-in, and attach
full-page screenshots for the 1440px desktop and 360px mobile projects. Local browser artifacts are written under ignored
`artifacts/playwright/`; CI retains them for 14 days for pull-request review.
Browser tests use the separate `resolvelab_e2e` database and a public test-fixture signing key, so
they never add identities or signing keys to the normal local-development database.

Accessibility checks cover WCAG 2.2 AA rules, keyboard focus, reduced motion, 360px reflow, 200%
text scaling, and critical authenticated states. Deterministic first-party transfer and DOM-node
budgets protect the landing and sample-report paths. See
[`docs/quality/accessibility-performance.md`](docs/quality/accessibility-performance.md) for the
budgets and manual release checklist.

Regenerate the checked-in synthetic product fixture with:

```bash
pnpm run fixtures:generate
```

The test suite verifies byte-for-byte reproduction, exact category counts, canonical schema validity, and every fake PII/secret canary location.

Use `pnpm run format` to apply JavaScript/TypeScript and Python formatting. CI installs only from `pnpm-lock.yaml` and `uv.lock`.

`pnpm run test:security` uses the immutable scanner image recorded in
[`infra/security/trivy-image.txt`](infra/security/trivy-image.txt) to scan locked dependencies,
repository secrets/configuration, and the built web, API, and worker production images. It requires
Docker and current vulnerability-database access; high or critical findings fail the command.
Narrow, expiring upstream exceptions are disclosed in
[`docs/security/vulnerability-exceptions.md`](docs/security/vulnerability-exceptions.md); an active
exception may impose a stricter deployment block than the scanner exit code alone.

## Local architecture

```mermaid
flowchart LR
    Browser["Browser"] --> Web["Next.js web + Better Auth"]
    Browser -->|"five-minute presigned PUT"| S3
    Web -->|"short-lived JWT"| API["FastAPI service"]
    API --> Postgres[("PostgreSQL + pgvector")]
    API --> S3["Silo S3 (local)"]
    API --> Temporal["Temporal dev server"]
    Temporal --> Worker["Worker process"]
    API -->|"temporary in-process privacy port"| Worker
    API -->|"temporary in-process category port"| Worker
    Worker -->|"deadline sweeps"| Postgres
    Worker -->|"raw deletion"| S3
    Web -. "privacy-safe OTLP" .-> Collector["OpenTelemetry Collector"]
    API -. "privacy-safe OTLP" .-> Collector
    Worker -. "privacy-safe OTLP" .-> Collector
```

Temporal uses the official embedded SQLite-backed development server. The worker registers the
identifier-only `EvaluateDatasetWorkflow` and its typed activity boundary; the public sample remains
deterministic and in-process so it needs no background infrastructure. PostgreSQL starts independently
with pgvector enabled for application state. [ADR-0022](docs/adr/0022-temporal-workflow-boundary.md)
records the workflow, retry, timeout, heartbeat, cancellation, and recovery boundary.

Local object storage is [Silo](https://github.com/pgsty/silo), a community-maintained MinIO fork, pinned
by digest and used only by account-free local and disposable synthetic tests. The official MinIO images
are no longer published. Production
uses private Cloudflare R2 EU-jurisdiction buckets. The application remains behind its S3-compatible
boundary; [ADR-0034](docs/adr/0034-r2-compatible-presigned-put.md) records the exact-key presigned PUT,
observed size/type validation, mismatch deletion, CORS, and external staging gates.

## Draft workflow

Private draft decisions run as a [LangGraph](https://docs.langchain.com/oss/python/langgraph/graph-api)
graph in [`draft_workflow.py`](services/api/src/resolvelab_api/draft_workflow.py):

```mermaid
flowchart LR
    Start([Held-out ticket]) --> Retrieve["Retrieve train evidence"]
    Retrieve --> Draft["Draft through the model gateway"]
    Draft --> Check["Check citations, risk, and score"]
    Check -->|"too little evidence, first attempt"| Retrieve
    Check -->|"anything else"| Done([Draft, human review, or abstain])
```

The first attempt reads up to 8 evidence items. If that isn't enough to draft from, the graph searches
once more with up to 20. Risky categories, unsupported drafts, and low scores go straight to a person
and are never retried. LangSmith tracing is forced off so ticket text can't be uploaded.

The default provider is a deterministic stand-in that always abstains, so nothing here calls a language
model until you switch one on.
[ADR-0038](docs/adr/0038-langgraph-draft-workflow.md) records the limits.

### Try it with Claude

The gateway can draft with Claude Opus 5.6 through
[LangChain](https://docs.langchain.com/oss/python/integrations/chat/anthropic). Put these in the
git-ignored `.env` and start the stack again:

```dotenv
RESOLVELAB_MODEL_PROVIDER=anthropic
RESOLVELAB_ANTHROPIC_API_KEY=
```

Each dataset then shows an empty tick box that says which redacted text goes to Anthropic, why, and how
long it is kept there. Until the owner ticks it, the server keeps using the stand-in for that dataset and
sends nothing. The answer is recorded, can be withdrawn, and is checked again right before every call.

Drafts spend money on your Anthropic account, roughly $0.03 each by estimate. The gateway stops at $0.50
per call, $1 per run, $5 per workspace per day, and `RESOLVELAB_MODEL_SITE_DAILY_LIMIT_USD` per day for
everyone together, which is $1 locally unless you change it. Outside local development the API won't start
with Claude on unless both the key and that limit are set. Draft quality with the real model hasn't been
measured. [ADR-0039](docs/adr/0039-claude-through-langchain.md) has the prices and
[ADR-0040](docs/adr/0040-consent-before-claude.md) the consent, deletion, and spending rules.

## Security, privacy, and failure boundaries

- Only synthetic data belongs in the repository, tests, fixtures, screenshots, or logs.
- `.env` files, uploads, provider responses, reports, and common credential formats are ignored.
- Browser mutations are accepted only from the exact configured origin. Production authentication
  cookies are host-only, `HttpOnly`, `Secure`, and `SameSite=Lax`; CSP, anti-framing, MIME-sniffing,
  referrer, permissions, opener, and HSTS headers are defined and tested in the repository.
- Better Auth owns the `auth` schema; ReplyGauge owns workspace authorization in the `application`
  schema. Upload admission requires a boolean verified-email JWT claim at both web and API boundaries;
  the API then loads workspace ownership itself.
- Private traffic is limited independently by salted client and workspace hashes, with no raw address
  retention. PostgreSQL atomically caps queued/running evaluations per workspace. The cached public
  sample has a UTC daily execution ceiling and an immediate environment kill switch; CAPTCHA remains
  deferred until privacy-safe abuse evidence justifies it.
- Private datasets and runs use explicit workspace predicates plus forced PostgreSQL row-level
  security. A cross-workspace lookup returns the same response as a missing resource.
- Synthetic CSV uploads go directly from the browser to a private S3-compatible bucket through a
  five-minute, exact-key presigned PUT. The browser sends only `Content-Type: text/csv`; the API
  records the raw deletion deadline before signing, independently checks stored type and size, deletes
  mismatches immediately, and reads at most 10 MB through the internal adapter for validation.
- Validation reports contain structure, hashes, canonical mappings, counts, and safe finding codes;
  filenames and row values do not enter application logs or report payloads. Formula-like cells are
  flagged and the export helper prefixes them before spreadsheet use. Oversized input is rejected
  before parsing and compressed/archive signatures are refused rather than decompressed.
- Privacy scanning runs behind a worker-owned interface. Presidio custom recognisers cover the
  synthetic person, email, phone, address, IP, payment, account, secret, tenant, and company/product
  patterns; deterministic fakes keep API tests fast. Only redacted rows enter PostgreSQL, and preview
  responses are limited to aggregate entity counts and three redacted examples.
- Automated detection is explicitly presented as risk reduction, not a guarantee. Three confirmations
  are required before approval; the audit record binds actor, time, dataset and mapping hashes, and
  detector version. Revalidation invalidates stale evidence and removes its redacted rows.
- Successful redaction deletes the raw object before approval can be recorded. Failed, abandoned, or
  interrupted attempts retain a durable 24-hour deadline; the independent worker retries deletion and
  records content-free overdue evidence. Redacted rows expire after seven days. User deletion removes
  primary rows and objects immediately and discloses that encrypted backups may remain inaccessible
  until the rolling seven-day restore window expires.
- Category discovery accepts only approved redacted rows. A recorded seed assigns a 70/15/15 split,
  stratified by the optional historical category. Clustering, naming, stability decisions, and
  representative evidence use train tickets only; validation and test tickets are assigned only after
  the taxonomy is fixed. Local 256-dimensional feature embeddings are cached by redacted-text hash,
  dataset, workspace, and provider version in pgvector and share the dataset's deletion deadline.
- Health responses expose stable component names and `available`/`unavailable` only—never hosts, ports, credentials, exceptions, or payloads.
- The worker process exposes liveness, owns the privacy implementation, runs the independent
  database-backed retention sweeper, and registers the Temporal evaluation workflow. Temporal history
  contains run, workspace, dataset, configuration, stage, and result identifiers only. Long activities
  heartbeat; cancellation prevents later expensive stages from being scheduled. The worker
  calls no external provider.
- The web server, API, model gateway, database budget ledger, object-store adapter, and Temporal
  activities emit allowlisted OpenTelemetry data through the local Collector debug exporter. The
  application boundary rejects free-form attributes and never records raw exception messages.
- Durable worker recovery, cancellation, activity timeouts, and retry profiles are implemented and
  exercised against the local Temporal server. Every evaluation stage is claimed through a unique,
  versioned database idempotency key before work starts. Its result and optional normalized billable
  usage commit once; exhausted retries create an identifier-only dead-letter record and set the run to
  `failed` or `completed_with_warnings`. Provider dispatch now reserves a conservative maximum cost
  atomically before work starts, enforcing run ceilings and workspace daily quotas across workers.
  Successful calls reconcile with one persisted model call and failed paid calls stay in the ledger, while the public zero-cost sample is cached
  and rate-limited using salted client-identity hashes. Workspace telemetry correlation uses a
  separate environment-scoped salt and never emits the workspace identifier itself.
- Model inputs use typed per-item and collection bounds and an explicit untrusted-data envelope;
  outbound privacy, schema, evidence, risk, budget, and human-review controls remain independent of
  the prompt. Audit records contain only workspace-scoped identifiers, hashes, versions, states, and
  bounded lifecycle evidence. CI pins actions by commit SHA and scans source plus built containers.

The current [threat model and data-flow review](docs/security/threat-model.md) and
[audit log review](docs/security/audit-log-review.md) list implemented controls, residual risks, and
the security work that remains release-gated.

See [`infra/README.md`](infra/README.md) for local-infrastructure boundaries. WP-2.5 completes the M2
synthetic-data exit gate, but real anonymised support exports remain prohibited until the production
security, workflow-recovery, privacy-documentation, and release gates pass.

## Production direction

The reviewed budget topology is recorded in
[ADR-0032](docs/adr/0032-deployment-and-operations.md): a separate EU-region Hostinger KVM 2-class VPS
running Caddy, web, private API, worker, PostgreSQL/pgvector, Temporal, and the Collector; private
external EU S3-compatible object/backup storage; and Grafana Cloud's free tier. The active n8n VPS is
explicitly outside scope. Purchase is conditional on the full synthetic 2 vCPU/8 GiB resource test. The
manifests and procedures are deployment inputs, not proof that any environment exists. See
[the operations index](docs/operations/README.md) and
[environment contract](infra/deployment/environment-contract.md). No account, paid plan, resource,
domain, email/model provider, or API may be created without explicit owner approval and a refreshed
cost review.

## Project status and licence

Through WP-4.5, ReplyGauge provides deterministic opportunity scoring, typed workflow candidates,
evidence-backed draft decisions, held-out evaluation, and a threshold-sensitive evaluation dashboard.
WP-5.1 adds the durable Temporal control plane and recovery tests; WP-5.2 adds transactional activity
idempotency, usage deduplication, and redacted dead-letter records. WP-5.3 adds atomic run budgets,
workspace daily quotas, and deterministic public-sample admission. WP-5.4 adds backend-neutral OTLP
traces and aggregate metrics with an application allowlist and a second collector-side deletion pass.
WP-5.5 adds a closed synthetic failure lab for all required retry, fallback, and terminal outcomes.
WP-6.1 adds a deterministic aggregate-only Markdown implementation brief with reproducibility
identifiers and metrics copied exactly from the results contract.
WP-6.2 adds a safely disabled n8n 2.33.1 template and verifies its import/export round trip in a
network-isolated, digest-pinned container.
WP-6.3 adds review-first previews, warnings, checksums, fifteen-minute expiry, setup guidance, and
explicit browser downloads for both public-sample export formats.
WP-7.1 adds explicit CSRF/CSP/cookie controls, complete private-endpoint isolation tests, bounded
prompt and CSV handling, hardened audit evidence, a reviewed threat model, and blocking dependency,
secret, configuration, and production-container scans.
WP-7.2 adds verified-email upload admission, layered hashed request limits, an atomic concurrent-run
cap, and public-sample daily-budget and kill-switch controls without adding a paid service or CAPTCHA.
WP-7.3 publishes the public privacy, security, retention, acceptable-use, methodology, model
disclosure, and limitations documentation. WP-7.4 adds isolated deployment Blueprints,
checksum-locked migrations, disposable restore proof, aggregate dashboards and alerts, a protected
synthetic smoke workflow, and operational runbooks without provisioning external infrastructure.
WP-7.5 adds tested WCAG 2.2 AA, 360 px reflow, 200% text scaling, reduced-motion, and deterministic
public-path performance budgets. WP-8.1 adds a three-moment guided sample story; WP-8.2 adds this
public, evidence-linked engineering case study without converting synthetic results into production
claims. WP-8.3 packages the reproducible, synthetic-only portfolio evidence and contributor path.
The public sample still makes zero external model calls or paid-service requests.

ReplyGauge is released under the [MIT licence](LICENSE). Report security problems as described in [SECURITY.md](SECURITY.md).
