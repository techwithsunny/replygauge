# ResolveLab product and technical specification

**Version:** 0.1  
**Status:** Draft for implementation  
**Owner:** Sunny Talwar  
**Primary build tool:** Codex  
**Target release:** Public beta

## 1. Product summary

ResolveLab is a public web application that helps small SaaS support teams evaluate where AI-assisted support automation is safe and economically useful before they buy or build a full automation platform.

A user uploads an anonymised CSV of resolved support tickets or selects a built-in sample dataset. ResolveLab identifies repetitive ticket categories, proposes routing and enrichment workflows, drafts evidence-backed replies, evaluates those proposals against held-out tickets, and produces an implementation brief. It reports projected deflection, quality, confidence, cost, latency, and human-review rates. It may export a disabled, credential-free n8n workflow template, but it never connects to or acts on a live support system.

The product must demonstrate production engineering, not merely prompt generation:

- privacy controls and automatic deletion;
- deterministic evaluation and regression testing;
- human approval before any consequential action;
- retries, timeouts, idempotency, and dead-letter handling;
- prompt and model version history;
- per-run budgets and cost accounting;
- complete, redacted traces for every analysis step;
- controlled failure injection;
- honest separation of measured results, estimates, and heuristics.

## 2. Product principles

1. **Evaluate before automating.** ResolveLab recommends and tests workflows; it does not operate a customer's help desk.
2. **Privacy before insight.** Raw ticket text is treated as sensitive even when the user says it is anonymised.
3. **Evidence over model confidence.** Every proposed reply and recommendation must cite the redacted tickets, aggregate patterns, or supplied knowledge used to produce it.
4. **Human review is a feature.** Low-confidence, high-risk, or unsupported cases are routed to a person by design.
5. **Reproducibility over spectacle.** A result must identify its dataset hash, split seed, evaluator version, prompt version, model configuration, and threshold configuration.
6. **Failure is visible.** Retries, degraded output, timeouts, malformed responses, and terminal failures appear in the run trace and report.
7. **No inflated ROI claims.** Financial and deflection outputs are projections with visible assumptions and uncertainty.

## 3. Problem and positioning

### 3.1 Problem

Support leaders often know that their teams answer repetitive questions, but they cannot easily determine:

- which categories are genuinely repetitive;
- which tickets have enough evidence for safe automation;
- how often the automation would abstain or require review;
- how a proposed workflow performs on unseen tickets;
- what the likely model cost and latency would be;
- what production controls are required to deploy it safely.

Existing demos tend to generate convincing replies without measuring reliability. Enterprise platforms can be expensive and require integration before a team knows whether the use case is valuable.

### 3.2 Positioning

ResolveLab is an **automation feasibility evaluator**, not a help-desk replacement. Its promise is:

> Upload past resolved tickets, safely test automation opportunities, and leave with an evidence-backed implementation plan.

### 3.3 Initial target users

- Head of Support or Customer Success at a 10–200 person SaaS company.
- Support Operations or CX Operations lead.
- Solutions engineer or automation consultant assessing a client workflow.
- Technical founder evaluating whether support automation is worth building.

## 4. Goals and non-goals

### 4.1 Public-beta goals

- A first-time user can complete a sample analysis in under five minutes.
- A signed-in user can upload a supported CSV, review the privacy scan, run an evaluation, and delete the run.
- The report identifies recurring categories and ranks automation candidates by volume, evidence coverage, quality, risk, and expected value.
- Draft replies are evaluated on a deterministic held-out split.
- Every result links to a redacted trace and an immutable run configuration.
- Users can export a Markdown implementation brief and a disabled n8n workflow JSON template.
- Failure-injection scenarios visibly exercise the reliability controls.

### 4.2 Non-goals for public beta

- Connecting directly to Zendesk, Intercom, Freshdesk, email, Slack, or a CRM.
- Sending replies, changing tickets, or triggering live webhooks.
- Training or fine-tuning a foundation model.
- Claiming statistically valid ROI from very small or unlabelled datasets.
- Supporting attachments, images, audio, or arbitrary file formats.
- Supporting regulated health, financial, legal, or government data.
- Multi-region enterprise deployment, SSO, SCIM, or custom retention policies.
- Exporting credentials or a published/active n8n workflow.

## 5. Scope by release

### 5.1 Demo slice

- Built-in synthetic ticket dataset.
- One end-to-end run.
- Category summary, one proposed workflow, a small held-out evaluation, and a trace viewer.
- No authentication and no user uploads.

### 5.2 Minimum viable product

- Authentication and isolated workspaces.
- CSV upload, mapping, validation, redaction preview, and deletion controls.
- Deterministic dataset splitting and category analysis.
- Reply generation with citations and abstention.
- Evaluation dashboard with cost and latency.
- Durable background execution, retries, idempotency, terminal failure handling, and budget enforcement.
- Markdown/PDF-ready implementation brief.

### 5.3 Public beta

- n8n-compatible disabled workflow export.
- Prompt/version comparison and regression suite.
- Failure-injection lab.
- Polished onboarding, sample mode, documentation, accessibility, rate limits, and abuse controls.

## 6. Primary user journey

1. The visitor opens the product and chooses **Try sample data** or **Analyse my CSV**.
2. For an upload, ResolveLab shows the privacy warning, supported schema, retention policy, and prohibited-data notice before accepting a file.
3. The user maps columns to ResolveLab's canonical ticket fields.
4. ResolveLab validates the file, scans for PII, creates a redacted preview, and reports detected entity types and counts without exposing those values in logs.
5. The user confirms that the preview is safe to process. Analysis does not begin before this approval.
6. ResolveLab creates a deterministic train/validation/test split and starts a durable evaluation run.
7. The user sees live progress, per-step status, elapsed time, cost used, budget remaining, and any retries or degraded steps.
8. The results page shows:
   - ticket taxonomy and repetitive categories;
   - automation opportunity ranking;
   - proposed routing/enrichment/answer workflow;
   - example drafts with evidence and confidence;
   - held-out evaluation metrics;
   - cost, latency, and human-review projections;
   - limitations and unsafe categories.
9. The user adjusts the confidence threshold or cost assumptions. Derived metrics update without rerunning model calls when possible.
10. The user exports an implementation brief or disabled n8n JSON, or deletes the run and all retained data.

## 7. Data contract

### 7.1 Supported file limits

Public beta defaults:

- CSV encoded as UTF-8;
- maximum 10 MB;
- 100–5,000 data rows;
- maximum 50 columns;
- maximum 20,000 characters in any text cell;
- malformed-row tolerance of 1%, after which the file is rejected with a downloadable validation report;
- formula-like values beginning with `=`, `+`, `-`, or `@` are escaped in all generated CSV exports to prevent spreadsheet formula injection.

Limits must be configurable without code changes.

### 7.2 Canonical ticket fields

| Field | Required | Description |
|---|---:|---|
| `ticket_id` | Yes | Stable unique identifier supplied by the user or generated on import. |
| `body` | Yes | Customer problem statement. May be mapped from description or conversation text. |
| `subject` | No | Short ticket title. |
| `created_at` | No | ISO timestamp or parseable date. |
| `category` | No | Historical category or intent label. |
| `priority` | No | Historical priority. |
| `status` | No | Historical final status. |
| `agent_reply` | No | Final human response. |
| `resolution_text` | No | Internal resolution or outcome. |
| `resolution_minutes` | No | Time to resolution, numeric. |
| `csat` | No | Numeric or mapped satisfaction value. |
| `knowledge_refs` | No | User-provided knowledge article identifiers or URLs. |

At least one of `agent_reply` or `resolution_text` is required for reply-quality evaluation. If neither exists, ResolveLab may still perform taxonomy and routing analysis but must label reply/deflection metrics unavailable.

### 7.3 Dataset modes

- **Synthetic sample:** bundled, versioned, public, and safe to retain.
- **User upload:** private, redacted, retention-limited, and isolated by workspace.
- **Fixture dataset:** repository-only synthetic data used by automated tests.

Real customer tickets must never enter source control, screenshots, analytics, error-reporting payloads, or test fixtures.

## 8. Functional requirements

### 8.1 Ingestion and privacy

- **FR-001:** The app shall offer a one-click synthetic sample run.
- **FR-002:** The app shall require authentication before accepting a user file.
- **FR-003:** The upload form shall display file limits, retention, prohibited-data guidance, and consent text.
- **FR-004:** The user shall map source columns to canonical fields and preview five rows locally or from a short-lived encrypted object.
- **FR-005:** The system shall validate types, duplicate IDs, missing bodies, oversized cells, malformed rows, and encoding before analysis.
- **FR-006:** The privacy pipeline shall detect and replace common names, email addresses, phone numbers, payment identifiers, addresses, IP addresses, account IDs, secrets, and custom company patterns.
- **FR-007:** The privacy preview shall show redacted examples and entity counts, never a list of detected raw PII.
- **FR-008:** The user shall explicitly approve the redacted preview before model processing.
- **FR-009:** The raw file shall be deleted immediately after successful redaction and no later than 24 hours after upload, including abandoned and failed runs.
- **FR-010:** The user shall be able to delete a run and its redacted rows, objects, reports, and trace payloads from the product UI.

### 8.2 Analysis and opportunity detection

- **FR-011:** The system shall create a deterministic split using a recorded seed and stratify by historical category when possible.
- **FR-012:** The system shall identify recurring intents using embeddings/clustering plus a versioned naming step.
- **FR-013:** The system shall let known historical categories remain visible alongside discovered categories.
- **FR-014:** Each category shall show volume, share, example redacted tickets, historical resolution consistency, evidence coverage, and risk flags.
- **FR-015:** The opportunity rank shall combine volume, repeatability, evidence availability, observed quality, estimated savings, and safety risk. The component scores and weights shall be visible.
- **FR-016:** The system shall propose routing, enrichment, draft-response, auto-resolution-candidate, or human-only treatment for each category.
- **FR-017:** Categories involving security, billing disputes, refunds, legal threats, safety, account ownership, identity, or sensitive data shall default to human review.

### 8.3 Reply generation and evidence

- **FR-018:** Draft replies shall use only the redacted ticket, allowed historical resolutions, and supplied knowledge evidence.
- **FR-019:** Every factual draft statement shall link to an evidence item or be marked as a proposed clarification.
- **FR-020:** The response contract shall be schema-validated and include `draft`, `citations`, `decision`, `risk_flags`, `missing_information`, and `confidence_components`.
- **FR-021:** `decision` shall be one of `draft_ready`, `needs_human_review`, or `insufficient_evidence`.
- **FR-022:** Confidence shall be derived from measurable components such as retrieval coverage, answer consistency, risk flags, and validation performance. Raw model self-confidence shall not be displayed as a probability.
- **FR-023:** A low-confidence or unsupported result shall abstain rather than fabricate a complete reply.

### 8.4 Evaluation

- **FR-024:** Proposed workflows shall be evaluated only against held-out tickets not used to create the taxonomy or examples.
- **FR-025:** The evaluator shall record the dataset hash, split seed, prompt versions, model configuration, threshold set, and code version.
- **FR-026:** Where ground-truth categories exist, routing shall report accuracy, macro F1, per-class precision/recall, and confusion data.
- **FR-027:** Reply evaluation shall report evidence coverage, unsupported-claim rate, task-completion rubric, abstention rate, and human-review rate.
- **FR-028:** A deterministic rules evaluator shall complement, not be replaced by, model-based judging.
- **FR-029:** A model judge shall not evaluate its own output with the same prompt and configuration without an explicit warning.
- **FR-030:** The system shall support threshold sweeps showing the quality-versus-coverage trade-off.
- **FR-031:** If labels are missing or the sample is too small, affected metrics shall be labelled `heuristic`, `directional`, or `unavailable` rather than `measured`.

### 8.5 Reports and exports

- **FR-032:** The result page shall contain an executive summary, category table, opportunity matrix, evaluation section, cost/latency section, risk register, and recommended pilot plan.
- **FR-033:** The implementation brief shall export as Markdown. PDF can be added after the Markdown report is stable.
- **FR-034:** The n8n export shall be valid workflow JSON for the supported n8n version and shall include a manual trigger, input validation, redaction placeholder, routing, confidence gate, human-approval stop, and terminal outcome nodes.
- **FR-035:** Exported workflows shall contain no credentials, secrets, customer endpoints, active schedules, or live outbound actions.
- **FR-036:** The export screen shall state that the template requires review, credential setup, environment-specific testing, and explicit activation inside the user's n8n instance.

### 8.6 Reliability and operations

- **FR-037:** Every run shall have a user-visible state: `queued`, `running`, `awaiting_privacy_approval`, `completed`, `completed_with_warnings`, `failed`, `cancelled`, or `deleting`.
- **FR-038:** Every activity shall define start-to-close timeout, retry policy, non-retryable errors, and idempotency key.
- **FR-039:** Model calls shall use a request fingerprint so a retry does not create duplicate cost when a successful response was already persisted.
- **FR-040:** Terminal failures shall create a dead-letter record with redacted metadata, cause, retry history, and an operator resolution state.
- **FR-041:** The user shall be able to cancel a run. Cancellation must stop new expensive work and schedule cleanup.
- **FR-042:** A run-level hard budget shall prevent further model calls when reached and return partial results with an explanation.
- **FR-043:** The trace view shall show every activity, duration, attempt, status, input/output schema summary, model/prompt version, token usage, cost, and error class without exposing raw PII or secrets.

### 8.7 Failure-injection lab

- **FR-044:** Failure injection shall be available only for the synthetic sample and non-production environments.
- **FR-045:** Supported scenarios shall include unavailable dependency, malformed model JSON, model timeout, rate limit, insufficient confidence, object-store failure, and worker termination.
- **FR-046:** Each scenario shall identify the expected retry, timeout, fallback, budget, trace, and terminal-state behaviour.
- **FR-047:** CI shall execute deterministic failure tests using mocked providers; the public demo may expose a safe interactive subset.

## 9. Metric definitions

All metrics must expose their formula and status: `measured`, `estimated`, `heuristic`, or `unavailable`.

### 9.1 Projected deflection rate

```text
eligible_held_out_tickets / all_held_out_tickets
```

A ticket is eligible only if the proposed workflow produces a correct-enough, evidence-backed result above the selected threshold with no mandatory-review risk. The UI must call this **projected deflection**, never actual deflection.

### 9.2 Routing quality

- Accuracy for an overall view.
- Macro F1 to prevent large categories from hiding poor small-category performance.
- Per-category precision and recall.
- Confusion matrix for labelled datasets.

### 9.3 Reply quality

- Evidence coverage: supported factual claims / all factual claims.
- Unsupported-claim rate.
- Required-step completion score from a versioned rubric.
- Semantic similarity to the historical resolution as a diagnostic, not proof of correctness.
- Human-review agreement on an optional manually labelled subset.

### 9.4 Human-review rate

```text
(needs_human_review + insufficient_evidence) / evaluated_tickets
```

### 9.5 Cost per evaluated and projected resolved ticket

```text
total_model_and_embedding_cost / evaluated_tickets
total_model_and_embedding_cost / projected_auto_resolved_tickets
```

The second value is unavailable when projected auto-resolved tickets is zero.

### 9.6 Latency

- End-to-end run duration.
- Per-ticket p50 and p95.
- Per-provider-call p50 and p95.
- Queue wait and retry delay shown separately from processing time.

### 9.7 Confidence calibration

When enough labelled examples exist, ResolveLab shall compare confidence bands with observed pass rates and show a reliability table or curve. With insufficient labels, confidence is displayed as a rubric score, not a calibrated probability.

## 10. Recommended architecture

### 10.1 Technology choices

| Area | Recommended choice | Reason |
|---|---|---|
| Web app | Next.js + TypeScript | Public product UI, server routes, strong ecosystem, deployable as one web service. |
| Evaluation service | Python + FastAPI | Data analysis, PII tooling, embeddings/evaluation libraries, typed API contracts. |
| Durable orchestration | Temporal | Durable workflows, activity retries/timeouts, cancellation, and recovery after worker failure. |
| Database | PostgreSQL | Durable application state, version history, metrics, and trace indexes. |
| Vector search | `pgvector` initially | Keeps the first release operationally simple; replace only if scale proves necessary. |
| Object storage | S3-compatible private bucket | Short-lived raw uploads, redacted artifacts, reports, and lifecycle deletion. |
| Privacy engine | Presidio plus custom recognisers | Extensible PII detection and replacement; always paired with user preview and additional controls. |
| Model access | Provider-neutral internal gateway | Central budgets, timeouts, schema validation, redaction checks, usage accounting, and test doubles. |
| Observability | OpenTelemetry | Correlated traces, metrics, and logs across web, API, workers, storage, and model calls. |
| Local development | Docker Compose | Reproducible Postgres, Temporal, object storage, web, API, and workers. |

Exact package versions shall be pinned when the repository is bootstrapped. The architecture should not expose provider SDK types outside the model gateway.

### 10.2 System diagram

```mermaid
flowchart LR
    U["User"] --> W["Next.js web app"]
    W --> A["FastAPI application API"]
    A --> P[("PostgreSQL + pgvector")]
    A --> O["Private object storage"]
    A --> T["Temporal service"]
    T --> K["Evaluation workers"]
    K --> R["PII redaction service"]
    K --> G["Model gateway"]
    G --> M["Configured model provider"]
    W --> C["Consent and human approval"]
    K --> X["OpenTelemetry collector"]
    A --> X
    W --> X
    X --> B["Trace, metric, and log backend"]
```

### 10.3 Trust boundaries

- Raw uploads exist only in a private object-store prefix and the privacy worker's memory/disk sandbox.
- Only redacted text may enter model prompts, traces, analytics, and derived artifacts.
- The model gateway rejects payloads that fail the final outbound privacy scan.
- Browser analytics receive only product events and aggregate counts, never ticket text or file names.
- n8n export is generated locally from a versioned template and contains no runtime secrets.

## 11. Evaluation workflow

The durable workflow is `EvaluateDatasetWorkflow(run_id)`.

1. `load_run_configuration`
2. `validate_upload`
3. `scan_and_redact`
4. `persist_redacted_dataset`
5. `delete_raw_upload`
6. `wait_for_privacy_approval`
7. `create_deterministic_split`
8. `build_or_load_embeddings`
9. `discover_and_name_categories`
10. `score_automation_opportunities`
11. `generate_workflow_candidates`
12. `evaluate_routing_on_holdout`
13. `generate_replies_on_holdout`
14. `evaluate_replies`
15. `aggregate_cost_latency_and_quality`
16. `generate_implementation_brief`
17. `generate_optional_n8n_template`
18. `schedule_retention_cleanup`

Each activity writes a small immutable result before completing. Workflow state contains identifiers, not entire datasets.

### 11.1 Retry policy

| Error class | Default behaviour |
|---|---|
| Network/transient 5xx | Exponential backoff with jitter, maximum 3 attempts. |
| Rate limit | Respect provider retry hint; maximum delay and run deadline enforced. |
| Model timeout | Retry once with the same request fingerprint, then use configured fallback or mark partial. |
| Malformed JSON | One repair attempt using a deterministic parser/repair path, then one fresh model call. |
| Validation/privacy failure | Non-retryable; request user correction or stop safely. |
| Budget exceeded | Non-retryable; complete with partial results and a visible budget warning. |
| Worker crash | Temporal resumes the activity according to its heartbeat and retry policy. |

### 11.2 Idempotency

Every expensive or mutating activity uses:

```text
idempotency_key = sha256(run_id + activity_name + input_hash + implementation_version)
```

The database enforces uniqueness. A repeated activity returns its persisted result when the key already completed successfully. Provider requests also store a request fingerprint and usage record transactionally.

### 11.3 Dead-letter handling

After retries are exhausted, the activity writes a `dead_letter_items` row containing only redacted diagnostic metadata. The run becomes `failed` or `completed_with_warnings` according to whether the failed step is required. Operator actions are `retry`, `dismiss`, or `superseded`; all are audited.

## 12. Data model

Core tables and important fields:

### `users`

- `id`, `email`, `created_at`, `deleted_at`

### `workspaces`

- `id`, `name`, `owner_user_id`, `created_at`

### `datasets`

- `id`, `workspace_id`, `name`, `source_type`
- `raw_object_key`, `redacted_object_key`
- `content_hash`, `row_count`, `schema_version`
- `raw_delete_due_at`, `raw_deleted_at`, `retention_delete_due_at`, `deleted_at`
- `privacy_status`, `privacy_summary_json`, `approved_at`, `approved_by`

### `evaluation_runs`

- `id`, `workspace_id`, `dataset_id`, `status`
- `configuration_json`, `split_seed`, `code_revision`
- `budget_limit_usd`, `cost_used_usd`
- `started_at`, `completed_at`, `cancelled_at`
- `warning_count`, `failure_code`

### `ticket_records`

- `id`, `dataset_id`, `external_ticket_id_hash`
- canonical redacted fields
- `split`, `historical_category`, `discovered_category_id`
- never stores raw PII

### `categories`

- `id`, `run_id`, `name`, `description`, `volume`
- `evidence_coverage`, `risk_level`, `recommended_treatment`
- component scores and opportunity score

### `workflow_candidates`

- `id`, `run_id`, `category_id`, `version`
- versioned steps, decision thresholds, required evidence, and human gates

### `prompt_versions`

- `id`, `purpose`, `semantic_version`, `template`, `schema_json`
- `content_hash`, `created_at`, `supersedes_id`, `change_note`

### `model_calls`

- `id`, `run_id`, `activity_id`, `request_fingerprint`
- provider/model/configuration identifiers
- prompt-version IDs, input/output token counts, cost, latency, status
- no unredacted prompts or responses

### `evaluation_results`

- `id`, `run_id`, `workflow_candidate_id`, `metric_name`
- `value`, `unit`, `status`, `sample_size`, `definition_version`, `details_json`

### `trace_spans`

- indexed projection of user-visible redacted span data; the telemetry backend remains the full operational source

### `dead_letter_items`

- `id`, `run_id`, `activity_name`, `error_class`, `attempts`
- `redacted_context_json`, `status`, `resolution_note`, timestamps

### `exports`

- `id`, `run_id`, `type`, `template_version`, `object_key`, `checksum`, `created_at`, `expires_at`

## 13. API outline

All routes are versioned under `/api/v1` and require workspace authorization except the public sample.

| Method | Route | Purpose |
|---|---|---|
| `POST` | `/datasets/upload-url` | Create a short-lived signed upload URL after validating declared size/type. |
| `POST` | `/datasets/{id}/validate` | Start validation and privacy scan. |
| `GET` | `/datasets/{id}/privacy-preview` | Return redacted examples and aggregate entity counts. |
| `POST` | `/datasets/{id}/approve` | Record explicit approval of the redacted dataset. |
| `DELETE` | `/datasets/{id}` | Start complete dataset/run deletion. |
| `POST` | `/runs` | Create an evaluation run from an approved dataset and configuration. |
| `GET` | `/runs/{id}` | Return run state and aggregate progress. |
| `POST` | `/runs/{id}/cancel` | Cancel outstanding work and schedule cleanup. |
| `GET` | `/runs/{id}/results` | Return report data and metric definitions. |
| `GET` | `/runs/{id}/traces` | Return redacted user-visible activity traces. |
| `POST` | `/runs/{id}/threshold-preview` | Recalculate derived metrics without new model calls. |
| `POST` | `/runs/{id}/exports/brief` | Generate a Markdown brief. |
| `POST` | `/runs/{id}/exports/n8n` | Generate a disabled n8n JSON template. |
| `POST` | `/sample/runs` | Create a rate-limited synthetic sample run. |

Mutating endpoints accept an `Idempotency-Key` header. Error responses use a stable machine-readable code plus a safe human message.

## 14. Model gateway contract

The gateway is the only code allowed to call external model APIs. It shall:

- accept typed operations rather than arbitrary prompts;
- require a prompt version and JSON output schema;
- perform outbound PII and secret scanning;
- apply per-call timeout, retry eligibility, and maximum token limits;
- check run and workspace budgets before dispatch;
- persist request fingerprints and usage atomically;
- validate and normalise the response;
- emit redacted OpenTelemetry spans;
- support deterministic mock and fault-injection providers;
- support at least one production provider without coupling the domain layer to it.

## 15. Prompt and version management

- Prompts live as versioned application assets, not inline strings scattered through code.
- A change to instructions, few-shot examples, output schema, retrieval strategy, or model configuration creates a new version.
- Completed runs always point to immutable versions.
- The UI can compare two runs only when it shows all configuration differences.
- A prompt version cannot become the default until the regression suite meets release thresholds.
- Production rollback changes the default version; it does not mutate past records.

## 16. n8n export contract

The public-beta export is a **template**, not a deployment mechanism.

Required nodes:

1. Manual Trigger.
2. Example ticket input.
3. Schema validation.
4. PII-redaction placeholder with a visible configuration note.
5. Category/router node.
6. Knowledge/evidence retrieval placeholder.
7. Draft generation placeholder.
8. Confidence and risk gate.
9. Human approval/wait node.
10. Success, review, insufficient-evidence, and error outcomes.

Export rules:

- use the documented n8n workflow JSON structure for a pinned supported version;
- include sticky-note instructions and environment-variable placeholders;
- exclude credential IDs and instance-specific values;
- leave the workflow inactive;
- use a manual trigger only;
- include an error branch and an idempotency-key field;
- validate generated JSON against repository fixtures and import it into a pinned n8n test container in CI.

## 17. Privacy, security, and retention

### 17.1 PII controls

Use Presidio analysis/anonymisation plus custom recognisers and deterministic regex/checksum rules. Automated PII detection is not perfect, so the product must combine it with:

- clear prohibition of regulated/highly sensitive datasets;
- user confirmation that the source is anonymised;
- redacted preview and explicit approval;
- an outbound scan immediately before any model call;
- secret-pattern detection for API keys, tokens, and credentials;
- no raw payloads in logs, traces, analytics, or error reporting.

### 17.2 Retention defaults

- Raw upload: delete immediately after redaction; hard maximum 24 hours.
- Redacted dataset and detailed traces: seven days by default.
- Aggregate report: 30 days by default, configurable downward by the user.
- Synthetic sample runs: ephemeral or retained only as non-user-specific aggregates.
- Backups: documented expiry and deletion propagation; UI must state that backup erasure may lag primary deletion by the defined backup-retention window.

### 17.3 Application security

- Workspace-level authorization on every object and row.
- Signed object URLs with short expiry, size limits, and content-type restrictions.
- Encryption in transit and at rest.
- CSRF protection where cookie sessions are used.
- Content Security Policy and secure cookie settings.
- Rate limits by IP, user, workspace, and expensive operation.
- Dependency, secret, and container scanning in CI.
- Audit events for upload, approval, run, export, cancellation, and deletion.
- No secrets in source, workflow exports, client bundles, telemetry, or support screenshots.

## 18. Observability

OpenTelemetry shall correlate traces, metrics, and logs using `run_id`, `workflow_id`, `activity_id`, and a privacy-safe `workspace_id` hash.

### 18.1 Required spans

- inbound HTTP request;
- dataset validation and redaction;
- each durable workflow activity and attempt;
- database transaction;
- object-store operation;
- embedding/model call;
- evaluation and report generation;
- cleanup/deletion.

### 18.2 Required metrics

- runs started/completed/failed/cancelled;
- activity retry count and terminal failure count;
- queue wait, activity latency, and end-to-end latency;
- model calls, tokens, cost, cache hits, timeouts, and malformed outputs;
- PII entities detected by type as aggregate counts only;
- raw-object deletion lag and overdue cleanup count;
- budget-exceeded count;
- n8n export validation failures.

### 18.3 Alerts

- raw object past deletion deadline;
- repeated privacy-scan failure;
- cost accounting mismatch;
- sustained workflow failure or queue backlog;
- dead-letter growth;
- elevated provider timeout/rate-limit rate;
- deletion job failure.

## 19. UX and page inventory

### Public

- Landing page with problem, sample report, privacy promise, and sample CTA.
- Sample run with guided explanation.
- Methodology page defining every metric and limitation.
- Privacy, security, retention, and acceptable-use pages.

### Authenticated

- Workspace home and recent runs.
- New analysis wizard: upload → mapping → privacy preview → configuration → confirmation.
- Live run page with progress, budget, retries, and cancellation.
- Results overview.
- Category and evidence explorer.
- Evaluation and threshold lab.
- Cost and latency view.
- Trace explorer.
- Implementation brief/export page.
- Data and deletion settings.

### UX requirements

- Responsive from 360 px mobile width through desktop.
- Full keyboard operation and visible focus states.
- WCAG 2.2 AA colour contrast target.
- Progress never relies on colour alone.
- Tables have mobile card alternatives.
- Errors state what happened, whether data is safe, whether the operation will retry, and what the user can do.

## 20. Testing strategy

### Unit tests

- CSV validation and mapping.
- Redaction recognisers and replacement behaviour.
- metric formulas and threshold sweeps.
- scoring weights and risk overrides.
- idempotency-key generation.
- budget calculation and enforcement.
- n8n template generation.

### Contract tests

- API request/response schemas.
- model gateway structured outputs.
- provider usage/cost normalisation.
- object-store lifecycle and signed URL constraints.
- n8n JSON import against the pinned test version.

### Integration tests

- sample run from start to report;
- upload through redaction approval;
- retry without duplicate model charge;
- cancellation and cleanup;
- terminal failure to dead-letter item;
- deletion across database, object store, and trace projection.

### Evaluation regression tests

- versioned synthetic golden dataset;
- fixed split seed;
- minimum routing macro F1;
- maximum unsupported-claim rate;
- minimum evidence coverage;
- maximum human-review rate only where quality floors remain satisfied;
- maximum cost and p95 latency budgets;
- explicit baseline comparison for every prompt/model change.

### Security tests

- cross-workspace authorization attempts;
- malicious CSV values and formula injection;
- prompt injection inside ticket text;
- secrets and PII reaching outbound payloads or telemetry;
- oversized/decompression/resource exhaustion cases;
- signed URL misuse;
- deletion and retention deadline tests.

## 21. Public-beta acceptance criteria

ResolveLab is ready for public beta only when:

1. A sample run completes end to end on a clean local setup and the deployed environment.
2. A supported CSV can be uploaded, mapped, redacted, approved, analysed, reported, and deleted.
3. Raw files are demonstrably deleted within the defined deadline, including failed and abandoned runs.
4. No test containing canary PII or secrets leaks into model logs, traces, analytics, or exports.
5. A worker can be terminated mid-run and the run resumes without duplicate records or model charges.
6. All required failure-injection scenarios have passing automated tests and visible trace outcomes.
7. Cost totals reconcile with individual usage records within a documented rounding tolerance.
8. Metrics show definitions, sample size, and measured/estimated/heuristic status.
9. Low-confidence and high-risk cases route to human review.
10. Generated n8n JSON imports successfully into the pinned test version, remains inactive, and contains no credentials.
11. The regression suite passes the approved quality, cost, and latency thresholds.
12. Accessibility, privacy, acceptable-use, methodology, and deletion documentation are published.

## 22. Product success metrics

### Activation

- Percentage of visitors who complete a sample run.
- Percentage of signed-in users who complete a first uploaded-data run.
- Median time from upload to useful result.

### Usefulness

- Percentage of completed runs with at least one candidate that passes the configured quality floor.
- Implementation brief export rate.
- n8n template export rate.
- User rating of whether the report changed an automation decision.

### Trust and reliability

- Run completion and partial-completion rates.
- Privacy/deletion deadline compliance.
- Unsupported-claim and abstention rates on the synthetic regression suite.
- Cost estimate versus actual model cost variance.
- Number of confirmed privacy incidents: target zero.

## 23. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Users upload identifiable or prohibited data | Pre-upload warning, detection, preview approval, outbound scan, short retention, easy deletion. |
| Clusters look plausible but are operationally meaningless | Show examples and stability, allow relabelling later, avoid claiming discovered labels are ground truth. |
| Model judges inflate model outputs | Pair deterministic checks with a different judge configuration and optional human labels. |
| Projected deflection is mistaken for real ROI | Prominent projection label, formulas, assumptions, confidence intervals where defensible. |
| Retries duplicate spend | Request fingerprints, transactionally persisted usage, idempotent activities. |
| n8n export creates a false sense of deployment readiness | Disabled manual-trigger template, no credentials, warnings, CI import test, human gate. |
| Architecture becomes too large for one builder | Ship the sample vertical slice first; add Temporal, upload privacy, and exports in gated milestones. |
| Public demo abuse creates high model cost | Sample caching, authentication for uploads, quotas, rate limits, hard run budgets, queue limits. |

## 24. Decisions to make before implementation

These choices should be recorded as architecture decision records during milestone 0:

1. Authentication provider and whether the public sample is anonymous.
2. Hosting targets for web, API/worker, Postgres, Temporal, and object storage.
3. Default model provider and public-demo budget.
4. Whether redacted ticket rows live in Postgres or encrypted columnar objects for the first release.
5. Exact default retention periods and backup-erasure statement.
6. Initial evaluation quality thresholds for the synthetic golden dataset.
7. Pinned n8n version and supported import contract.

## 25. Reference foundations

- [Presidio text anonymisation](https://microsoft.github.io/presidio/text_anonymization/) describes analyzer and anonymizer components and redaction/replacement options. Its documentation also warns that automated detection cannot guarantee discovery of all sensitive information, which is why ResolveLab adds user preview, prohibited-data rules, and outbound scanning.
- [OpenTelemetry concepts](https://opentelemetry.io/docs/concepts/) and its [observability primer](https://opentelemetry.io/docs/concepts/observability-primer/) provide the trace, metric, log, and span model used for correlated run telemetry.
- [Temporal documentation](https://docs.temporal.io/) provides the durable-execution model used for crash recovery and long-running evaluation workflows.
- [n8n documentation](https://docs.n8n.io/) defines the workflow platform targeted by the optional disabled export. Export compatibility must still be tested against a pinned version in CI.

