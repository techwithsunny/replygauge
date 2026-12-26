# Architecture decision records

Architecture decision records (ADRs) capture choices that are expensive to reverse or that constrain later work packets. Accepted ADRs are the repository's current decision baseline; they do not claim the described feature has been implemented.

## Decision index

| ADR                                                      | Decision                                            | Status   |
| -------------------------------------------------------- | --------------------------------------------------- | -------- |
| [0001](0001-authentication.md)                           | Authentication and anonymous sample access          | Accepted |
| [0002](0002-hosting-and-environments.md)                 | Hosting targets and environment isolation           | Accepted |
| [0003](0003-model-provider-and-gateway.md)               | Model provider and gateway boundary                 | Accepted |
| [0004](0004-data-location-and-retention.md)              | Data location, retention, and deletion propagation  | Accepted |
| [0005](0005-m1-orchestration.md)                         | Temporary M1 runner and Temporal migration boundary | Accepted |
| [0006](0006-telemetry-backend.md)                        | OpenTelemetry pipeline and telemetry backend        | Accepted |
| [0007](0007-n8n-export-version.md)                       | Pinned n8n export/import contract                   | Accepted |
| [0008](0008-evaluation-release-thresholds.md)            | Initial synthetic evaluation release thresholds     | Accepted |
| [0009](0009-cross-language-contract-conformance.md)      | Cross-language contract ownership and conformance   | Accepted |
| [0010](0010-auth-schema-and-workspace-enforcement.md)    | Authentication schema and workspace enforcement     | Accepted |
| [0011](0011-private-upload-and-validation.md)            | Private signed upload and validation boundary       | Accepted |
| [0012](0012-presidio-redaction-boundary.md)              | Presidio redaction and safe-preview boundary        | Accepted |
| [0013](0013-privacy-approval-evidence.md)                | Hash-bound privacy approval and invalidation        | Accepted |
| [0014](0014-retention-enforcement-and-deletion.md)       | Durable retention and deletion enforcement          | Accepted |
| [0015](0015-category-discovery-baseline.md)              | Train-only category-discovery baseline              | Accepted |
| [0016](0016-opportunity-scoring-policy.md)               | Train-only opportunity-scoring policy               | Accepted |
| [0017](0017-workflow-candidate-generation.md)            | Typed workflow-candidate generation                 | Accepted |
| [0018](0018-governed-model-gateway.md)                   | Governed provider-neutral model gateway             | Accepted |
| [0019](0019-train-only-evidence-citations.md)            | Train-only evidence retrieval and citation checks   | Accepted |
| [0020](0020-deterministic-draft-decision-policy.md)      | Deterministic draft, abstain, and review policy     | Accepted |
| [0021](0021-held-out-evaluation-metrics.md)              | Reproducible held-out evaluation metrics            | Accepted |
| [0022](0022-temporal-workflow-boundary.md)               | Temporal identifier-only workflow boundary          | Accepted |
| [0023](0023-idempotency-and-dead-letters.md)             | Activity idempotency and redacted dead letters      | Accepted |
| [0024](0024-budget-reservations-and-sample-admission.md) | Atomic budgets and public-sample admission          | Accepted |
| [0025](0025-application-telemetry-boundary.md)           | Privacy-safe application telemetry                  | Accepted |
| [0026](0026-deterministic-failure-lab.md)                | Deterministic public failure lab                    | Accepted |
| [0027](0027-deterministic-markdown-brief.md)             | Deterministic aggregate-only Markdown brief         | Accepted |
| [0028](0028-disabled-n8n-template-boundary.md)           | Safely disabled n8n template boundary               | Accepted |
| [0029](0029-ephemeral-export-review-flow.md)             | Ephemeral review-first export delivery              | Accepted |
| [0030](0030-public-beta-security-boundaries.md)          | Public-beta application security boundaries         | Accepted |
| [0031](0031-abuse-and-cost-admission.md)                 | Layered abuse and cost admission                    | Accepted |
| [0032](0032-deployment-and-operations.md)                | Deployment topology and operational release gates   | Accepted |
| [0033](0033-privacy-safe-launch-instrumentation.md)      | Privacy-safe aggregate launch instrumentation       | Accepted |
| [0034](0034-r2-compatible-presigned-put.md)              | R2-compatible direct browser upload                 | Accepted |
| [0035](0035-replygauge-product-identity.md)              | ReplyGauge public identity and technical namespace  | Accepted |
| [0036](0036-email-otp-and-cookie-consent.md)             | Numeric email OTP and explicit cookie consent       | Accepted |
| [0037](0037-privacy-inbox-auto-reply.md)                 | Forward-first privacy inbox acknowledgement         | Accepted |
| [0038](0038-langgraph-draft-workflow.md)                 | LangGraph draft workflow with one wider search      | Accepted |
| [0039](0039-claude-through-langchain.md)                 | Claude through LangChain, for local use only        | Accepted |
| [0040](0040-consent-before-claude.md)                    | Consent, deletion, and a site limit before Claude   | Accepted |

## Record format

Every ADR includes its status and date plus these sections:

- context;
- decision;
- consequences;
- alternatives considered;
- specification alignment;
- revisit trigger;
- references.

Replace an accepted decision with a new ADR rather than silently rewriting its history. Small clarifications and corrected links may update an existing record without changing the decision.

## Specification decision register

The decisions requested by [specification section 24](../spec.md#24-decisions-to-make-before-implementation) are resolved as follows:

| Specification decision                       | Record                                            |
| -------------------------------------------- | ------------------------------------------------- |
| Authentication provider and anonymous sample | [ADR-0001](0001-authentication.md)                |
| Hosting targets                              | [ADR-0002](0002-hosting-and-environments.md)      |
| Model provider and public-demo budget        | [ADR-0003](0003-model-provider-and-gateway.md)    |
| Redacted-row location                        | [ADR-0004](0004-data-location-and-retention.md)   |
| Retention periods and backup erasure         | [ADR-0004](0004-data-location-and-retention.md)   |
| Initial evaluation thresholds                | [ADR-0008](0008-evaluation-release-thresholds.md) |
| Pinned n8n version and import contract       | [ADR-0007](0007-n8n-export-version.md)            |

WP-0.2 additionally records the M1 orchestration sequence in [ADR-0005](0005-m1-orchestration.md) and the telemetry backend in [ADR-0006](0006-telemetry-backend.md), as required by the [roadmap](../roadmap.md#wp-02--record-architecture-decisions).

WP-0.3 records the cross-runtime schema strategy in [ADR-0009](0009-cross-language-contract-conformance.md).

WP-2.1 records identity-schema ownership, private-route enforcement, row-level security, and tracked
local migrations in [ADR-0010](0010-auth-schema-and-workspace-enforcement.md).

WP-2.2 records the direct-upload trust boundary, safe validation reports, and time-bounded raw-object
obligation in [ADR-0011](0011-private-upload-and-validation.md).

WP-2.3 records the model-free Presidio recognisers, redacted-row location, and bounded privacy preview
in [ADR-0012](0012-presidio-redaction-boundary.md).

WP-2.4 records actor-bound approval evidence and stale-evidence invalidation in
[ADR-0013](0013-privacy-approval-evidence.md).

WP-2.5 records immediate raw deletion, the independent database-backed sweeper, redacted-row expiry,
and user-visible deletion evidence in [ADR-0014](0014-retention-enforcement-and-deletion.md).

WP-3.1 records deterministic splitting, provider-neutral local feature embeddings, dataset-scoped
pgvector caching, stability handling, and versioned naming in
[ADR-0015](0015-category-discovery-baseline.md).

WP-3.2 records train-only component scoring, versioned weights, deterministic ranking, and the
mandatory-review override in [ADR-0016](0016-opportunity-scoring-policy.md).

WP-3.3 records the strict candidate-validation boundary, deterministic account-free provider, typed
workflow steps, and temporary M3 generation identity in
[ADR-0017](0017-workflow-candidate-generation.md).

WP-4.1 records typed gateway operations, immutable prompt assets, final outbound privacy scans,
schema repair/retry, fingerprint idempotency, and provider-neutral usage accounting in
[ADR-0018](0018-governed-model-gateway.md).

WP-4.2 records held-out query/train-source separation, stable opaque evidence IDs, active-scope
citation resolution, and deterministic unsupported-claim checks in
[ADR-0019](0019-train-only-evidence-citations.md).

WP-4.3 records independent confidence-rubric calculation, mandatory-risk overrides, safe
abstention, and active-citation reconstruction in
[ADR-0020](0020-deterministic-draft-decision-policy.md).

WP-4.4 records test-only evaluation, metric formulas and availability states, the separate judge
boundary, and immutable baseline-versus-candidate configuration in
[ADR-0021](0021-held-out-evaluation-metrics.md).

WP-5.1 records the Temporal workflow sequence, identifier-only history boundary, explicit retry and
timeout profiles, heartbeat recovery, and prompt cancellation behavior in
[ADR-0022](0022-temporal-workflow-boundary.md).

WP-5.2 records transactional activity claims, result and usage uniqueness, lease recovery, redacted
dead-letter context, and required-versus-optional terminal run states in
[ADR-0023](0023-idempotency-and-dead-letters.md).

WP-5.3 records atomic pre-dispatch reservations, run and workspace limits, idempotent settlement,
and salted public-sample admission in [ADR-0024](0024-budget-reservations-and-sample-admission.md).

WP-5.4 records the implemented SDK lifecycle, application allowlist, one-way workspace correlation,
and collector defense-in-depth in [ADR-0025](0025-application-telemetry-boundary.md).

WP-5.5 records the closed synthetic scenario catalogue, declarative retry machine, and content-free
public trace contract in [ADR-0026](0026-deterministic-failure-lab.md).

WP-6.1 records deterministic Markdown rendering, exact results-contract metrics, reproducibility
identifiers, Markdown escaping, and an aggregate-only export boundary in
[ADR-0027](0027-deterministic-markdown-brief.md).

WP-6.2 records the closed n8n node allowlist, disabled manual-only template, placeholder integration
boundary, and network-isolated import round trip against an immutable image digest in
[ADR-0028](0028-disabled-n8n-template-boundary.md).

WP-6.3 records the public sample's fifteen-minute, non-persisted review window, strict delivery
contract, explicit download action, and deferred private-export lifecycle in
[ADR-0029](0029-ephemeral-export-review-flow.md).

WP-7.1 records the explicit same-origin mutation boundary, browser headers and cookie posture,
untrusted model-input envelope, bounded plain-CSV policy, content-free audit evidence, and
digest/SHA-pinned security scanning in [ADR-0030](0030-public-beta-security-boundaries.md).

WP-7.2 records verified-email upload admission, hashed client/workspace limits, database-enforced
concurrent-run caps, the public daily execution ceiling, kill switch, and evidence-gated CAPTCHA
decision in [ADR-0031](0031-abuse-and-cost-admission.md).

WP-7.4 records the dedicated budget VPS, self-hosted PostgreSQL/Temporal, private external S3,
disposable synthetic staging, immutable migration/restore controls, owner-gated manual release, and
aggregate operational alert surface in
[ADR-0032](0032-deployment-and-operations.md).

WP-8.4 records the closed product-event contract, same-origin collection path, salted admission,
aggregate-only counters, and bounded usefulness response in
[ADR-0033](0033-privacy-safe-launch-instrumentation.md).

Deployment readiness replaces the POST-specific upload mechanism from ADR-0011 and ADR-0032 with
the R2-compatible presigned PUT, immediate mismatch deletion, and external staging gate in
[ADR-0034](0034-r2-compatible-presigned-put.md).

WP-8.5 records the ReplyGauge public identity and stable technical namespace in
[ADR-0035](0035-replygauge-product-identity.md), and the numeric signup OTP, scoped transactional
email provider, essential-cookie boundary, and explicit anonymous-measurement choice in
[ADR-0036](0036-email-otp-and-cookie-consent.md).

WP-8.7 records the email-only, forward-first privacy acknowledgement, reply-loop suppression, fixed
content boundary, and human-review requirement in
[ADR-0037](0037-privacy-inbox-auto-reply.md).

## Specification deviations

There is one historical, time-bounded implementation-sequencing deviation:

- The target architecture uses Temporal for durable workflows, while the pre-beta implementation began
  with an in-process implementation of the same orchestration port. [ADR-0005](0005-m1-orchestration.md)
  confined M1 to deterministic synthetic work. WP-5.1 closes this deviation for private evaluation
  control flow through [ADR-0022](0022-temporal-workflow-boundary.md); the public synthetic sample stays
  intentionally in-process and account-free.

ADR-0032 deliberately supersedes ADR-0002's managed Vercel/Render/Neon/R2/Temporal Cloud targets to
meet the owner-approved portfolio budget. The dedicated Hostinger topology preserves the private
service, pgvector, durable-workflow, S3-compatible, and provider-neutral boundaries, but accepts a
single-host availability tradeoff with mandatory external backups. Local Silo, a
maintained MinIO fork, is a development and disposable synthetic-test adapter, not production storage.
