# ReplyGauge implementation roadmap

**Companion document:** [spec.md](./spec.md)  
**Delivery model:** Small, testable Codex work packets  
**Suggested duration:** Eight focused weeks for one builder, adjustable to available time

## 1. How to use this roadmap with Codex

Treat each numbered work packet as one task and usually one pull request. Do not ask Codex to “build ReplyGauge” in a single prompt. For every packet:

1. Start with the relevant section of `spec.md` and the packet's acceptance criteria.
2. Ask Codex to inspect the repository and propose a short file-level plan before editing.
3. Require tests in the same task as implementation.
4. Run the task's verification commands and inspect the UI when it changes.
5. Commit only after the packet's exit criteria pass.
6. Record architecture changes in an ADR rather than silently diverging from the specification.

Use this task template:

```text
Implement work packet <ID> from ReplyGauge/roadmap.md.

Read ReplyGauge/spec.md first, especially sections <sections>.
Inspect the existing repository before proposing changes. Preserve unrelated work.
Give me a concise implementation plan, then implement the complete packet with tests.
Do not expand scope beyond the packet. Do not use real customer ticket data.
Run the listed verification commands and report any remaining risks or decisions.
```

## 2. Delivery rules

- The main branch should remain runnable after every packet.
- Use synthetic data only throughout development and CI.
- Pin dependencies and infrastructure image versions.
- Every external service has an interface plus a deterministic local fake.
- Every model operation has a typed schema and prompt version.
- Every milestone ends with a demonstrable user outcome, not only backend plumbing.
- Do not start user uploads until privacy, cleanup, and deletion paths exist.
- Do not start public deployment until cost limits, rate limits, and abuse controls exist.
- Do not call an n8n file compatible until CI imports it into the pinned version.

## 3. Milestone overview

| Milestone | Outcome | Target |
|---|---|---:|
| M0 | Decisions, repository, contracts, synthetic fixtures | Week 1, first half |
| M1 | Sample dataset vertical slice | Week 1, second half |
| M2 | Safe upload, mapping, redaction, approval, deletion | Week 2 |
| M3 | Category and opportunity analysis | Week 3 |
| M4 | Drafting, held-out evaluation, confidence gates | Week 4 |
| M5 | Durable execution, cost controls, traces, failure lab | Week 5 |
| M6 | Reports and disabled n8n export | Week 6 |
| M7 | Public-beta hardening and deployment | Week 7 |
| M8 | Portfolio polish, launch, and evidence | Week 8 |

## 4. M0 — Foundation and decisions

### Objective

Create a reproducible monorepo with documented decisions, typed contracts, and safe synthetic data. No model calls are required yet.

### WP-0.1 — Bootstrap the monorepo

**Build**

- `apps/web`: Next.js TypeScript application.
- `services/api`: FastAPI application.
- `services/worker`: Python worker package shared with the API domain layer.
- `packages/contracts`: generated or source-of-truth API schemas.
- `infra`: Docker Compose and local service configuration.
- `fixtures`: synthetic datasets only.
- root commands for format, lint, type-check, unit tests, integration tests, and development.

**Acceptance criteria**

- One documented command starts the web app, API, Postgres, Temporal, and S3-compatible local storage.
- Health endpoints report dependency state without leaking secrets.
- CI installs from lockfiles and runs formatting, lint, types, and tests.
- `.env.example` contains names and safe descriptions, never credentials.

### WP-0.2 — Record architecture decisions

Create ADRs for:

- authentication;
- hosting and environments;
- model provider/gateway boundary;
- data location and retention;
- Temporal versus a simpler temporary runner for M1;
- telemetry backend;
- pinned n8n version.

**Acceptance criteria**

- Each ADR contains context, decision, consequences, alternatives, and revisit trigger.
- `spec.md` deviations are linked to an ADR.

### WP-0.3 — Define contracts and state machines

Implement schema definitions for canonical tickets, datasets, privacy summaries, runs, workflow candidates, evidence citations, model outputs, metrics, traces, exports, and error responses.

**Acceptance criteria**

- Python and TypeScript validate the same golden JSON fixtures.
- Run-state transitions reject invalid moves.
- Model result schemas reject missing citations, unknown decisions, and invalid confidence components.

### WP-0.4 — Build synthetic fixtures

Create a believable 300-ticket SaaS dataset with at least six categories:

- password/access issue;
- invoice question;
- integration configuration;
- product how-to;
- suspected security issue;
- cancellation/refund request.

Include historical replies, resolutions, categories, timestamps, resolution times, and a controlled set of fake PII canaries.

**Acceptance criteria**

- A generator script reproduces the fixture from a fixed seed.
- The fixture contains no real names, companies, emails, ticket text, or proprietary material.
- Expected category counts and canary locations are asserted in tests.

### M0 exit gate

- Clean clone works locally.
- CI is green.
- Contracts and run state machine are tested.
- The fixture is demonstrably synthetic.

## 5. M1 — Sample vertical slice

### Objective

Deliver the first visible product: click **Try sample data**, run a deterministic analysis, and see a useful report and trace.

### WP-1.1 — Product shell and onboarding

Build the landing page, sample CTA, methodology placeholder, application shell, and responsive navigation.

**Acceptance criteria**

- A mobile and desktop user can start a sample run in one click.
- Accessibility checks cover landmarks, labels, keyboard navigation, focus, and contrast.
- The UI clearly calls results projections and the data synthetic.

### WP-1.2 — Deterministic sample runner

Implement an in-process runner behind the orchestration interface. It may be replaced by Temporal later but must use the same activity contracts.

Activities:

- load fixture;
- validate;
- deterministic split;
- load a checked-in baseline taxonomy;
- score one workflow candidate;
- aggregate baseline metrics;
- generate report data.

**Acceptance criteria**

- Repeated runs with the same fixture/version/seed return identical outputs.
- Activity attempts and durations appear in a simple trace list.
- The run can finish without any paid model call.

### WP-1.3 — Results dashboard

Build:

- executive summary;
- category volume chart/table;
- ranked opportunity cards;
- projected deflection, human review, cost, and latency cards;
- metric status and methodology tooltips;
- trace drawer.

**Acceptance criteria**

- Every metric shows its definition, sample size, and status.
- The report identifies security and refunds as mandatory human-review categories.
- Empty, partial, and failed states are present.

### WP-1.4 — First end-to-end test

Automate sample CTA → progress → completed report.

**Acceptance criteria**

- The test checks visible results and trace steps, not implementation details.
- A screenshot is captured for desktop and mobile visual review.

### M1 exit gate

A public-looking sample demo works reliably without uploads, authentication, or external models.

## 6. M2 — Safe CSV ingestion and deletion

### Objective

Allow private uploads only after the complete privacy and lifecycle path is enforceable.

### WP-2.1 — Authentication and workspace isolation

**Acceptance criteria**

- Users can sign in and own a workspace.
- Every dataset/run query is scoped by workspace.
- Cross-workspace tests receive a non-revealing denial.

### WP-2.2 — Signed upload and file validation

Implement direct private-object upload, declared and observed file limits, CSV parsing, canonical column mapping, validation report, and formula-injection protection.

**Acceptance criteria**

- Unsupported type, size, encoding, row count, cell size, and malformed-row cases are tested.
- Uploaded objects are private and have a cleanup deadline at creation time.
- File names and row content never enter logs or analytics.

### WP-2.3 — PII and secret redaction

Integrate Presidio behind a privacy-service interface, add custom recognisers, and create a deterministic fake for tests.

**Acceptance criteria**

- Canary PII types are detected and replaced.
- Redacted previews show examples and aggregate entity counts only.
- Outbound payload tests fail if any canary survives.
- UI warns that automated detection is not a guarantee.

### WP-2.4 — Privacy approval gate

Build mapping → validation → preview → explicit approval states.

**Acceptance criteria**

- Analysis cannot start before recorded approval.
- Changing the mapping or source invalidates prior approval.
- Audit events identify approver, time, dataset hash, and redaction version.

### WP-2.5 — Retention and deletion

Implement immediate raw deletion after redaction, hard-deadline sweeper, user deletion, redacted-data expiry, and deletion audit evidence.

**Acceptance criteria**

- Success, failure, abandonment, cancellation, and user-delete paths all remove raw objects.
- An overdue raw object triggers an alert in tests.
- User deletion removes database rows, objects, exports, and trace projection or marks them for documented asynchronous deletion.

### M2 exit gate

A signed-in user can safely upload, map, preview, approve, and delete a synthetic CSV; raw-file cleanup is proven by integration tests.

## 7. M3 — Taxonomy and opportunity engine

### Objective

Replace baseline results with useful analysis while keeping outputs inspectable.

### WP-3.1 — Embedding and category pipeline

Implement provider-neutral embeddings, caching by redacted-text hash, clustering, stability diagnostics, and versioned category naming.

**Acceptance criteria**

- No validation/test ticket influences discovered taxonomy beyond the specified split rules.
- Small/unstable clusters become `Other` or human-review candidates.
- Every category links to representative redacted evidence.

### WP-3.2 — Opportunity scoring

Implement visible component scores for volume, repeatability, resolution consistency, evidence coverage, risk, estimated effort, and value.

**Acceptance criteria**

- Weights live in versioned configuration.
- Mandatory-review risk overrides a high volume/value score.
- Unit tests cover boundary values and ranking ties.

### WP-3.3 — Workflow candidate generator

Generate routing, enrichment, draft-reply, auto-resolution-candidate, and human-only recommendations using a typed contract.

**Acceptance criteria**

- Each step identifies input, output, required evidence, timeout, error path, and human gate.
- Recommendations include reasons against automation, not only reasons for it.
- Invalid model JSON cannot enter the domain database.

### WP-3.4 — Category explorer UI

Build category drill-down, redacted examples, historical consistency, risk flags, score explanation, and recommended treatment.

### M3 exit gate

The system finds stable repetitive categories in the golden dataset and explains why each is or is not a good automation candidate.

## 8. M4 — Reply generation and held-out evaluation

### Objective

Demonstrate that proposed automation is tested against unseen tickets and abstains safely.

### WP-4.1 — Model gateway

Implement typed operations, prompt registry, schema validation, outbound privacy scan, timeouts, token limits, usage normalisation, cost calculation, deterministic fake, and request fingerprints.

**Acceptance criteria**

- Domain code imports no provider SDK.
- A duplicate request fingerprint returns the persisted result and cost.
- Malformed output follows the defined repair/retry policy.
- Canary PII and secrets are blocked before dispatch.

### WP-4.2 — Evidence retrieval and citations

Retrieve allowed historical resolutions/knowledge items and create stable evidence IDs.

**Acceptance criteria**

- Draft facts point to evidence IDs.
- Deleted or out-of-scope evidence cannot be cited.
- Unsupported statements are detected by deterministic checks where possible.

### WP-4.3 — Draft, abstain, and review decisions

Implement `draft_ready`, `needs_human_review`, and `insufficient_evidence` with explicit risk overrides.

**Acceptance criteria**

- Security, identity, legal, refund, and unsupported cases route to review.
- The UI never presents an abstention as a failed answer.
- Confidence components are visible; model self-confidence is not presented as a probability.

### WP-4.4 — Held-out evaluator

Implement routing metrics, reply rules, separate model-judge adapter, threshold sweeps, human-review rate, projected deflection, cost, and latency.

**Acceptance criteria**

- Train/validation/test leakage tests pass.
- Metric formulas match the specification.
- Unlabelled or undersized data produces honest unavailable/directional states.
- Baseline versus candidate results are reproducible from the recorded run configuration.

### WP-4.5 — Evaluation UI

Build confusion view, quality-versus-coverage chart, threshold control, example review table, cost/latency breakdown, and limitations panel.

### M4 exit gate

A user can see how a candidate performed on held-out tickets, which cases abstained, why review was required, and what the quality/cost trade-off looks like.

## 9. M5 — Production reliability and observability

### Objective

Make the portfolio demonstrate durable, observable, cost-controlled execution under failure.

### WP-5.1 — Temporal workflows

Move the orchestration interface to Temporal workflows and activities without changing domain results.

**Acceptance criteria**

- Worker restart during an evaluation resumes the run.
- Cancellation stops new expensive activities.
- Activity retries and timeouts match the error matrix.
- Workflow histories contain identifiers, not large ticket payloads.

### WP-5.2 — Idempotency and dead-letter records

**Acceptance criteria**

- Database uniqueness protects every expensive/mutating activity.
- A forced retry creates one logical result and one billable usage record.
- Exhausted retries create a redacted dead-letter record and correct run state.

### WP-5.3 — Budgets and quotas

Implement per-call estimates, run hard budgets, workspace quotas, sample caching, and rate limits.

**Acceptance criteria**

- A run cannot exceed its hard budget by dispatching new calls.
- Partial results explain budget exhaustion.
- Cost totals reconcile with call records within the declared tolerance.

### WP-5.4 — OpenTelemetry instrumentation

Instrument web, API, workflows, activities, database, object store, and model gateway.

**Acceptance criteria**

- One run is traceable end to end by `run_id`.
- Ticket text, prompts containing ticket text, PII values, secrets, and file names do not appear in exported telemetry.
- Required metrics and alerts have automated configuration tests where possible.

### WP-5.5 — Failure-injection lab

Implement deterministic injected failures for unavailable dependency, malformed JSON, timeout, rate limit, insufficient confidence, storage error, and worker termination.

**Acceptance criteria**

- CI proves the expected retry/fallback/terminal behaviour for every scenario.
- The public sample exposes only safe scenarios and clearly labels injected failures.
- Trace UI shows attempts, delays, fallbacks, and outcome.

### M5 exit gate

The demo can visibly survive a worker crash, block a budget overrun, avoid duplicate spend, and explain a terminal failure through traces.

## 10. M6 — Implementation brief and n8n export

### Objective

Turn analysis into a useful deliverable without pretending it is ready for production deployment.

### WP-6.1 — Markdown implementation brief

Generate:

- executive recommendation;
- dataset/method summary;
- ranked categories;
- proposed pilot workflow;
- quality, cost, latency, and review metrics;
- assumptions and limitations;
- reliability controls;
- rollout plan and risk register.

**Acceptance criteria**

- The brief contains run/prompt/configuration identifiers.
- Every metric is consistent with the results API.
- Export contains only redacted examples.

### WP-6.2 — n8n template generator

Implement the contract in `spec.md` from a versioned template.

**Acceptance criteria**

- Generated workflow is inactive and starts with Manual Trigger.
- No credentials, endpoints, schedules, or active outbound actions are present.
- Human approval and error branches are visible.
- CI imports the JSON into the pinned n8n container.

### WP-6.3 — Export UX

Build preview, warnings, download, checksum, expiry, and setup instructions.

### M6 exit gate

Users can download a trustworthy implementation brief and a demonstrably importable but safely disabled n8n template.

## 11. M7 — Public-beta hardening and deployment

### Objective

Make the service safe, understandable, and affordable for invited public users.

### WP-7.1 — Security hardening

- Threat model and data-flow review.
- Cross-workspace authorization suite.
- CSRF/CSP/cookie settings.
- Dependency, container, and secret scanning.
- Prompt-injection and resource-exhaustion tests.
- Audit log review.

### WP-7.2 — Abuse and cost controls

- Verified email for uploads.
- Per-IP and per-workspace limits.
- Concurrent-run cap.
- Daily public-demo budget and kill switch.
- CAPTCHA or equivalent only if abuse data justifies it.

### WP-7.3 — Privacy and methodology documentation

Publish:

- privacy policy;
- retention/deletion details including backups;
- acceptable use and prohibited data;
- security overview;
- evaluation methodology and metric definitions;
- model/provider disclosure;
- known limitations.

### WP-7.4 — Deployment and operations

- staging and production environments;
- migrations and rollback;
- backups and restore test;
- dashboards and alerts;
- synthetic smoke run after deployment;
- incident and provider-outage runbooks.

### WP-7.5 — Accessibility and performance

**Acceptance criteria**

- WCAG 2.2 AA target audit has no critical violations.
- Mobile result pages remain usable at 360 px.
- Large report tables virtualise or paginate.
- Public landing and sample paths meet agreed performance budgets.

### M7 exit gate

All public-beta acceptance criteria in `spec.md` pass in staging, then production smoke tests pass with cost and deletion monitoring enabled.

## 12. M8 — Portfolio and launch

### Objective

Make the project easy for users, hiring managers, and technical reviewers to understand and verify.

### WP-8.1 — Public demo story

Create a guided sample with three clear moments:

1. repetitive categories are discovered;
2. a tempting automation is rejected because evidence/confidence is insufficient;
3. a safe category shows measured quality, cost, latency, and human-review trade-offs.

### WP-8.2 — Engineering case study

Write a public case study covering:

- the customer problem;
- architecture and trust boundaries;
- evaluation design;
- idempotency and failure handling;
- observability and cost controls;
- privacy trade-offs;
- before/after regression results;
- what remains deliberately out of scope.

### WP-8.3 — Portfolio evidence pack

Prepare:

- 90-second product video;
- architecture diagram;
- sample implementation brief;
- trace/failure screenshots;
- public regression summary;
- repository setup and contribution guide;
- seeded demo account or anonymous sample path.

### WP-8.4 — Launch instrumentation

Track privacy-safe product events only:

- sample started/completed;
- upload flow started/completed;
- run completed/failed;
- brief/n8n export;
- delete requested/completed;
- usefulness rating.

Never track file names, ticket contents, prompts, replies, evidence, or PII counts tied to an identifiable user.

### WP-8.5 — ReplyGauge launch identity, email OTP, and cookie consent

- Rebrand every user-visible product surface, generated artifact, and public document to ReplyGauge.
- Keep the established lowercase `resolvelab` technical namespace stable and document the boundary.
- Replace link-based signup verification with a six-digit, five-minute email OTP and bounded retries.
- Keep essential security cookies separate from optional anonymous usage measurement.
- Require explicit consent before launch events and provide persistent Cookie settings.
- Verify desktop and mobile signup, OTP errors, consent choices, and privacy copy before deployment.

### WP-8.6 — Production launch and live verification

- Render a professional, accessible, tracking-free transactional OTP email with a plain-text fallback.
- Release an exact reviewed `main` revision to the dedicated Hostinger VPS.
- Keep the public sample behind its launch gate until HTTPS, health, backup, telemetry, and synthetic
  smoke checks pass.
- Verify the live OTP, consent, R2 upload/deletion, restore, and rollback paths without real ticket data.
- Record launch evidence without credentials, raw uploads, email addresses, OTPs, or private provider
  responses.

### WP-8.7 — Privacy inbox acknowledgement

- Keep `privacy@replygauge.app` routed to one verified private destination for human review.
- Process the address through a dedicated Cloudflare Email Routing Worker that forwards the original
  message without parsing, storing, or logging its body.
- Send a branded plain-text and HTML acknowledgement only after forwarding succeeds and only when
  the inbound message is eligible for an automatic reply.
- Suppress replies to automated senders, mailing lists, bounces, and messages that request automatic
  response suppression.
- Keep the Worker email-only, without a public HTTP route, message storage, analytics payloads, or
  committed destination addresses.

**Acceptance criteria**

- Tests cover forwarding, acknowledgement content, reply-loop suppression, malformed envelope
  addresses, missing configuration, and reply failure after successful forwarding.
- The acknowledgement matches the ReplyGauge transactional-email identity, includes a plain-text
  fallback, promises no unsupported response time, and states that a human review is still required.
- A test from an external mailbox reaches the verified destination and receives one acknowledgement;
  the test records no sender, subject, message body, attachment, or destination address in the repo.
- Rollback changes the routing action back to the existing verified destination without changing MX
  records or the public privacy address.

### M8 exit gate

A reviewer can use the product, understand the engineering decisions, inspect reliability evidence, and reproduce the synthetic evaluation without receiving private access.

## 13. Verification commands to establish during M0

Names may change with the chosen tooling, but the root repository should expose equivalents to:

```bash
npm run format:check
npm run lint
npm run typecheck
npm run test
npm run test:integration
npm run test:e2e
npm run test:evaluation
npm run test:security
npm run test:n8n-import
```

Python-native commands may sit behind these root scripts. CI and local development must use the same commands.

## 14. Release gates

### Alpha gate

- M0–M4 complete.
- Sample and upload flows work in staging.
- Quality metrics are honest and reproducible.
- Manual test users only.

### Private beta gate

- M5–M6 complete.
- Privacy, deletion, budgets, alerts, and failure tests pass.
- n8n export is import-tested.
- Invite-only users with strict quotas.

### Public beta gate

- M7 complete.
- All public-beta acceptance criteria pass.
- Incident, provider-outage, deletion, and cost-kill-switch runbooks tested.
- Public documentation published.

### Portfolio launch gate

- M8 complete.
- Synthetic demo remains available even if paid model calls are disabled.
- Case study and reproducibility instructions are public.

## 15. Deferred backlog

Only consider these after public-beta usage validates demand:

- knowledge-base upload and freshness scoring;
- human annotation and reviewer agreement workflows;
- side-by-side provider/model experiments;
- multilingual tickets and language-specific PII recognisers;
- Zendesk/Intercom read-only connectors;
- team workspaces and reviewer roles;
- historical experiment comparison;
- custom risk policies;
- deployment-ready n8n packages for authenticated customers;
- real pilot telemetry import to compare projected versus actual deflection.

## 16. Recommended first Codex task

```text
Create the initial ReplyGauge monorepo for work packet WP-0.1.

Read ReplyGauge/spec.md and ReplyGauge/roadmap.md completely first. Inspect the
workspace and confirm where the new project should live. Propose the exact
directory structure and pinned toolchain before editing. Then implement only
WP-0.1 with a Next.js TypeScript web app, FastAPI service, shared contracts
location, Docker Compose for local dependencies, root quality commands, and CI.

Use synthetic placeholders only. Do not add model calls, uploads, authentication,
or business logic yet. Add tests and run every WP-0.1 verification command.
Document setup and any architecture decision that must be made before WP-0.2.
```
