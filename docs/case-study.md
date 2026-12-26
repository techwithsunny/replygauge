# ReplyGauge engineering case study

> **Evidence boundary:** every result on this page comes from ReplyGauge's versioned synthetic
> fixtures and deterministic test doubles. It is product evidence, not a production benchmark or a
> claim about real customer support traffic.

ReplyGauge asks a question that most support-automation demos skip: **which work can be automated
safely, and what evidence justifies that decision?** The product turns a historical ticket dataset
into a reviewable evaluation. It finds repetitive categories, proposes bounded workflows, tests them
on held-out tickets, and exposes quality, projected deflection, cost, latency, and human-review
trade-offs before any live-system integration is considered.

The anonymous sample is deliberately useful without an account, private data, a paid model, or a
cloud service. Its 300 tickets are generated from a fixed seed, its run configuration is immutable,
and its report contains aggregate results rather than ticket text.

## The customer problem

Small SaaS support teams often know that agents repeat answers, but repetition alone does not make a
category safe to automate. A convincing draft can still be unsupported, trained on the example it is
being judged against, or attached to a workflow that retries twice and charges twice.

ReplyGauge is positioned as an **automation feasibility evaluator**, not a help-desk replacement. A
support leader should be able to answer four questions before buying or building automation:

1. Which categories are stable and repetitive?
2. Which decisions have enough approved evidence?
3. What happens on unseen tickets, low confidence, or failure?
4. What quality, review, cost, and latency boundaries would govern a pilot?

The product therefore refuses to send replies or alter support systems. It produces evidence-backed
drafts, explicit abstentions, a disabled implementation template, and a reproducible brief for human
review.

## Architecture and trust boundaries

```mermaid
flowchart LR
    Visitor["Anonymous or authenticated browser"]
    Web["Next.js web + self-hosted auth"]
    API["FastAPI workspace API"]
    Store["Private S3-compatible storage"]
    DB[("PostgreSQL + pgvector")]
    Temporal["Temporal control plane"]
    Worker["Privacy and evaluation worker"]
    Gateway["Provider-neutral model gateway"]
    Provider["External model provider"]
    OTel["OpenTelemetry collector"]

    Visitor -->|"same-origin request"| Web
    Visitor -->|"short-lived signed CSV POST"| Store
    Web -->|"short-lived scoped token"| API
    API -->|"workspace predicates + RLS"| DB
    API -->|"bounded object operation"| Store
    API -->|"identifier-only workflow start"| Temporal
    Temporal -->|"identifier-only activity input"| Worker
    Worker -->|"redacted rows + aggregates"| DB
    Worker -->|"typed, redacted operation"| Gateway
    Gateway -->|"schema-bounded request"| Provider
    Web -. "allowlisted telemetry" .-> OTel
    API -. "allowlisted telemetry" .-> OTel
    Worker -. "allowlisted telemetry" .-> OTel
```

The main boundary is not “inside versus outside the VPC.” It is **raw versus redacted and approved**:

| Boundary                 | Permitted                                                                | Refused                                                          |
| ------------------------ | ------------------------------------------------------------------------ | ---------------------------------------------------------------- |
| Browser → object storage | One size-, type-, key-, and time-bounded CSV upload                      | Public reads, archives, arbitrary keys, or oversized objects     |
| API/worker → database    | Workspace-scoped state, hashes, redacted rows, and aggregates            | Raw uploads, credentials, and cross-workspace results            |
| Temporal → worker        | Identifiers, versions, attempts, cancellation, and result references     | Ticket bodies, prompts, or provider responses                    |
| Model gateway → provider | Typed, redacted, size-bounded operations after privacy and budget checks | Canary PII, secrets, arbitrary prompts, or unreserved spend      |
| Services → telemetry     | Allowlisted IDs, hashes, states, counts, timings, and costs              | Ticket text, filenames, prompts, PII, secrets, or raw exceptions |

The complete security review is in the [threat model](security/threat-model.md). Architectural choices
and their revisit triggers are indexed in the [ADR register](adr/README.md).

## Evaluation design

The public sample uses the checked-in [synthetic fixture](../fixtures/synthetic/README.md), generated
from seed `20260817`. It contains 300 tickets across six categories and an intentional set of fake PII
canaries. A byte-level content hash makes fixture drift visible.

Evaluation is designed around separation and reproducibility:

- the recorded seed creates a stratified 210/45/45 train, validation, and test split;
- taxonomy and representative evidence are derived from train data only;
- validation and test tickets are assigned after the taxonomy is fixed;
- reply candidates may cite only allowed train evidence;
- held-out rules report routing, evidence, abstention, review, cost, and latency outcomes;
- each metric carries a value, unit, sample size, definition version, and a status such as
  `measured`, `estimated`, `heuristic`, or `unavailable`;
- missing evidence and mandatory-risk categories abstain or route to a person.

The anonymous journey evaluates a product how-to candidate on seven held-out tickets. The current
deterministic result reports 100% evidence coverage and 100% safe-decision accuracy for that small,
synthetic subset. It converts that narrow result into **16% projected deflection** across the full
fixture and **84% projected human review**. The UI labels the subset quality as measured, the coverage
projections as estimated, and the 33 ms activity sum as heuristic. The provider cost is measured at
$0 because the sample makes zero model calls.

Those labels are part of the result, not a footnote. Seven synthetic examples are insufficient to
claim production accuracy, and the implementation says so in the report and export.

## Idempotency and failure handling

Durable execution is split into a control plane and an idempotent data plane:

1. Temporal carries identifiers, versions, retry state, timeouts, heartbeats, and cancellation—not
   ticket payloads.
2. Every expensive or mutating activity claims a versioned database idempotency key before work.
3. Model requests use a request fingerprint. A completed fingerprint returns its persisted result and
   usage instead of dispatching again.
4. Budget is reserved transactionally before a provider call and settled against the normalized
   usage record afterward.
5. Exhausted retries create an identifier-only dead-letter record and move the run to `failed` or
   `completed_with_warnings` according to whether the step is required.

The synthetic failure lab exercises unavailable dependencies, malformed JSON, timeouts, rate limits,
insufficient confidence, object-store errors, and worker termination. Each scenario declares its
expected attempts, delay or fallback, terminal state, and review outcome. The UI makes an injected
failure visible without turning it into a real outage or external charge.

See [ADR-0022](adr/0022-temporal-workflow-boundary.md),
[ADR-0023](adr/0023-idempotency-and-dead-letters.md), and
[ADR-0026](adr/0026-deterministic-failure-lab.md) for the boundaries behind those choices.

## Observability and cost controls

ReplyGauge uses OpenTelemetry at the web, API, worker, database, object-store, workflow, and model
gateway boundaries. The application emits from a closed attribute allowlist, then the collector
performs a second deletion pass before export. A run can be correlated by opaque identifiers without
putting ticket text or a raw workspace ID into telemetry.

Cost protection is layered rather than delegated to a provider dashboard:

- conservative cost reservation before dispatch;
- a hard budget per run and a daily quota per workspace;
- one billable usage record per request fingerprint;
- separate hashed request limits for anonymous and authenticated traffic;
- an atomic cap on concurrent workspace runs;
- a cached, zero-model public sample with a daily execution ceiling and kill switch.

The deployment manifests include aggregate dashboards and alerts for overdue deletion, cost
reconciliation, dead-letter growth, queue backlog, provider errors, and application errors. They are
versioned operational inputs; they do **not** prove that production has been provisioned. The
[deployment runbook](operations/deployment.md) keeps that distinction explicit.

## Privacy trade-offs

ReplyGauge treats every upload as sensitive even when a user calls it anonymised. The intended upload
flow combines file limits, a private signed upload, structural validation, Presidio plus custom
recognisers, a redacted preview, explicit approval, a final outbound scan, and deletion controls.

That approach has deliberate trade-offs:

- **Detection reduces risk; it does not guarantee anonymisation.** The product prohibits regulated or
  highly sensitive data and requires a human to approve the preview.
- **Short retention limits exposure but reduces historical comparison.** Raw files are deleted after
  redaction with a 24-hour hard maximum; redacted rows expire after seven days by default.
- **Aggregate traces improve safety but limit debugging detail.** Operators see versions, schemas,
  states, attempts, costs, and safe error classes—not the original conversation.
- **Local sample evidence is easy to reproduce but does not validate production distribution shift.**
  A real pilot would require a fresh, privacy-approved evaluation and its own acceptance thresholds.

The public sample avoids this upload boundary entirely: it uses bundled synthetic data and emits no
ticket text in its API report, screenshots, or telemetry.

## Before and after regression results

The held-out evaluator has a four-case synthetic regression fixture that compares a human-only
baseline with one confidence- and evidence-gated candidate. These values are deterministic test
expectations, not field performance:

| Metric                             | Human-only baseline | Gated candidate | Status and interpretation                           |
| ---------------------------------- | ------------------: | --------------: | --------------------------------------------------- |
| Projected deflection               |                  0% |             25% | Directional; one of four synthetic cases qualifies  |
| Human-review rate                  |                100% |             75% | Directional; three cases remain with people         |
| Quality                            |         Unavailable |            100% | Directional; calculated only on the qualifying case |
| Cost per evaluated ticket          |               $0.00 |           $0.01 | Synthetic normalized usage fixture                  |
| Cost per projected resolved ticket |         Unavailable |           $0.04 | Derived from the one qualifying case                |
| Per-ticket p95 latency             |                0 ms |          400 ms | Deterministic fixture timing, not deployed latency  |

The same regression also expects 75% routing accuracy, macro F1 of approximately `0.73335`, a 50%
reply human-review rate, and a 25% abstention rate. Threshold coverage falls from 50% at `0.70`, to
25% at `0.80`, to 0% at `0.95`, where quality becomes unavailable instead of being reported as zero.

The executable source of truth is
[`services/api/tests/test_held_out_evaluation.py`](../services/api/tests/test_held_out_evaluation.py).
Leakage tests reject non-test evaluation cases and any validation/test evidence offered to a held-out
reply. Changes to formulas, thresholds, prompts, models, or evidence rules are expected to update
these assertions deliberately rather than silently improving a dashboard number.

## What remains deliberately out of scope

ReplyGauge does not currently claim that it:

- sends a support reply, updates a ticket, invokes a live webhook, or deploys an n8n workflow;
- proves real-world deflection, ROI, provider latency, or accuracy from synthetic data;
- supports attachments, regulated data, SSO, SCIM, multi-region operation, or enterprise retention;
- fine-tunes a foundation model or lets provider SDK types leak into the domain layer;
- has a live production environment merely because deployment manifests exist;
- has passed the public-beta or portfolio launch gate before deployed smoke, release, and evidence
  checks are complete.

The n8n export is inactive, credential-free, manual-triggered, import-tested, and gated by human
review. Cloud resources, a domain, a mail provider, and any billable model provider remain owner
decisions rather than hidden prerequisites. Claude is off by default. When an owner turns it on, a
dataset is sent only after its own owner agrees, as
[ADR-0040](adr/0040-consent-before-claude.md) explains.

## Reproduce the evidence

No private access or paid API is required:

```bash
cp .env.example .env
openssl rand -base64 48
# Paste the generated value after BETTER_AUTH_SECRET= in the ignored .env file.
docker compose up --build
```

Open the anonymous sample at <http://localhost:3000/sample?autostart=1>. To verify the contracts and
regressions from locked dependencies, follow the [repository setup](../README.md#quality-commands)
and run:

```bash
pnpm run test
pnpm run test:integration
pnpm run test:e2e
```

The browser suite captures 1440 px and 360 px synthetic sample evidence under the ignored
`artifacts/playwright/` directory. WP-8.3 adds the portfolio evidence pack so reviewers can inspect
and regenerate selected artifacts without private data.

## Evidence ledger

| Claim                                               | Versioned evidence                                                                                                                                  |
| --------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| Fixture is deterministic and synthetic              | [generator and manifest tests](../fixtures/tests/test_synthetic_fixture.py)                                                                         |
| Public sample is deterministic and aggregate-only   | [sample evaluation tests](../services/api/tests/test_sample_evaluation.py)                                                                          |
| Evaluation rejects split/evidence leakage           | [held-out evaluator tests](../services/api/tests/test_held_out_evaluation.py)                                                                       |
| Duplicate model fingerprints do not duplicate cost  | [model gateway tests](../services/api/tests/test_model_gateway.py)                                                                                  |
| Activity results and usage commit once              | [activity-record tests](../services/worker/tests/test_activity_records.py)                                                                          |
| Failure scenarios have explicit outcomes            | [failure-lab tests](../services/api/tests/test_failure_lab.py)                                                                                      |
| Telemetry refuses sensitive attributes              | [API telemetry tests](../services/api/tests/test_telemetry_api.py) and [worker boundary tests](../services/worker/tests/test_telemetry_boundary.py) |
| Export is aggregate-only and deterministic          | [implementation-brief tests](../services/api/tests/test_implementation_brief.py)                                                                    |
| Disabled n8n JSON round-trips in the pinned runtime | [n8n import harness](../infra/n8n/test-import.sh)                                                                                                   |
| Accessibility and performance budgets are automated | [quality gate](quality/accessibility-performance.md)                                                                                                |
