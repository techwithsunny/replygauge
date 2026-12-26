# ReplyGauge threat model and data-flow review

- Review scope: WP-7.1–WP-7.2 public-beta hardening
- Reviewed: 2026-08-19
- Data assumption: synthetic fixtures only until every public-beta release gate passes
- Method: trust-boundary data-flow review plus STRIDE threat enumeration

## Security objectives

ReplyGauge must keep one workspace from learning that another workspace's resources exist, prevent
unreviewed or private content from crossing the model and telemetry boundaries, delete retained data
on schedule, keep workflows and exports non-consequential by default, and make security-relevant
state changes attributable without recording ticket content.

The highest-impact assets are authentication sessions, private upload objects, redacted ticket rows,
workspace and run identifiers, model and budget records, export artifacts, and audit evidence. Raw
uploads are the most sensitive asset and have the shortest permitted lifetime.

## Actors and assumptions

- An anonymous visitor may run only the synthetic sample and its safe failure scenarios.
- An authenticated workspace owner may operate only on objects resolved through their workspace.
- Uploaded CSV content is always hostile and sensitive, even when described as anonymised.
- Model providers, browser extensions, package registries, container registries, and telemetry
  backends are external systems and are not trusted with raw ticket content or credentials.
- Local Compose credentials are public development values and are never valid production secrets.
- Operators may access production infrastructure under a future least-privilege deployment role;
  that role and its break-glass process belong to WP-7.4.

## Data-flow diagram

```mermaid
flowchart LR
  Visitor["Anonymous or authenticated browser"]
  Web["Next.js + Better Auth"]
  API["FastAPI workspace API"]
  Store["Private S3-compatible storage"]
  DB[("PostgreSQL + RLS")]
  Temporal["Temporal control plane"]
  Worker["Privacy and evaluation worker"]
  Gateway["Provider-neutral model gateway"]
  Provider["External model provider"]
  OTel["OpenTelemetry collector"]

  Visitor -->|"same-origin request + host-only session"| Web
  Visitor -->|"short-lived signed CSV POST"| Store
  Web -->|"short-lived bearer token"| API
  API -->|"workspace-scoped query"| DB
  API -->|"bounded object read/delete"| Store
  API -->|"identifier-only workflow start"| Temporal
  Temporal -->|"identifier-only activity input"| Worker
  Worker -->|"redacted rows and aggregate results"| DB
  Worker -->|"raw-object deletion"| Store
  Worker -->|"typed, redacted operation"| Gateway
  Gateway -->|"bounded prompt + schema"| Provider
  Web -.->|"allowlisted attributes"| OTel
  API -.->|"allowlisted attributes"| OTel
  Worker -.->|"allowlisted attributes"| OTel
```

## Trust boundaries and permitted data

| Boundary                | Permitted across boundary                                                                                    | Explicitly forbidden                                                                |
| ----------------------- | ------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------- |
| Browser → web           | Auth requests, aggregate sample requests, private mutation JSON                                              | Cross-origin credentialed mutations                                                 |
| Browser → object store  | One CSV under signed key, declared type and size, before expiry                                              | Public reads, arbitrary keys, archives, oversized objects                           |
| Web → API               | Short-lived bearer token, typed JSON, idempotency key, validated client address through the controlled proxy | Browser cookies, filenames, arbitrary incoming header passthrough                   |
| API/worker → PostgreSQL | Workspace-scoped state, redacted rows, hashes, aggregate evidence                                            | Raw ticket text outside the bounded redacted ticket table, raw uploads, credentials |
| Temporal → worker       | IDs, versions, retry/cancellation state                                                                      | Ticket bodies, prompts, provider responses                                          |
| Gateway → provider      | Typed, redacted, size-bounded untrusted input plus output schema, for a dataset whose owner agreed           | Canary PII, secrets, unbounded arbitrary prompts, any dataset without consent       |
| Services → telemetry    | Allowlisted identifiers, hashes, counts, states, timing, cost                                                | Ticket text, prompts, filenames, secrets, raw errors, workspace ID                  |
| Generator → export      | Aggregate synthetic evidence or approved redacted evidence                                                   | Credentials, live endpoints, active schedules, unreviewed automatic download        |

## Threat register

| ID  | STRIDE class             | Threat                                                           | Current controls and verification                                                                                                                                                                                                                                        | Residual risk / owner                                                                               |
| --- | ------------------------ | ---------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------- |
| T01 | Spoofing                 | Forged or replayed session accesses private APIs                 | Better Auth signed host-only cookies; exact trusted origin; short-lived JWT; issuer/audience/JWKS verification; verified-email upload gate; auth rate limits                                                                                                             | Account recovery and production mail-provider operations require release review                     |
| T02 | Tampering                | Cross-site request mutates a workspace                           | SameSite=Lax, Secure production cookies, Better Auth CSRF/origin checks, and an independent exact-origin + Fetch Metadata check on every private mutation; unit tests reject cross-site and credentialed origin-less requests                                            | A deployment with a wrong `BETTER_AUTH_URL` fails closed and requires operator correction           |
| T03 | Repudiation              | A user denies upload, approval, or deletion                      | Workspace-scoped audit events bind opaque actor ID, resource ID, timestamp, hashes/state only; upload is idempotent; database rejects private-text-shaped evidence keys                                                                                                  | Run/cancel/private-export events must ship atomically with those future endpoints                   |
| T04 | Information disclosure   | Workspace A enumerates workspace B                               | Explicit workspace predicates plus forced RLS; missing and cross-workspace responses are indistinguishable across the complete private dataset endpoint matrix                                                                                                           | Production DB roles and RLS grants require WP-7.4 deployment verification                           |
| T05 | Information disclosure   | PII or secrets reach a provider or telemetry                     | Presidio/custom recognition, approval gate, final outbound scan, typed model operations, telemetry allowlist and collector deletion pass, canary tests                                                                                                                   | Detection is imperfect; prohibited-data policy and user preview remain required                     |
| T06 | Elevation of privilege   | Browser or model input changes system instructions               | User text is JSON-encoded inside explicit untrusted-input markers; instruction hierarchy precedes data; provider output is schema-validated; risky/unsupported cases route to review                                                                                     | Prompt injection cannot be eliminated; model/provider changes require regression and red-team tests |
| T07 | Denial of service        | Oversized, compressed, or pathological input exhausts memory/CPU | 10 MB object read cap; row/column/cell limits; immediate pure-validator size rejection; archive/compression magic rejection; bounded model collections and strings; request/model deadlines; per-client/workspace limits; database concurrent-run cap                    | CSV parsing remains in-process; production load evidence may require queue-specific limits          |
| T08 | Tampering                | Dependency or CI action is replaced                              | Lockfiles, Dependabot, full-SHA GitHub Actions, digest-pinned Trivy, filesystem vulnerability/secret/misconfiguration scan, and built-image scan                                                                                                                         | Vulnerability databases and unfixed findings change over time and require triage                    |
| T09 | Information disclosure   | Signed upload URL is misused                                     | Private bucket, key scoped to workspace/dataset, five-minute expiry, content type and maximum length policy, cleanup deadline recorded before signing                                                                                                                    | CDN/WAF and cloud bucket-policy validation belong to WP-7.4                                         |
| T10 | Denial of service / cost | Anonymous sample or provider calls cause spend                   | Deterministic zero-cost sample, salted client/workspace rate buckets, cache-before-budget admission, daily sample execution ceiling, kill switch, concurrent-run cap, run hard budgets, workspace daily quotas, one daily limit for the whole site, request fingerprints | Production thresholds require monitoring and tuning; CAPTCHA remains evidence-gated                 |
| T11 | Tampering                | n8n artifact acts on a live system                               | Closed node allowlist, inactive workflow, Manual Trigger, no credentials/endpoints/schedules, human stop, network-disabled import test                                                                                                                                   | A user can alter it after download; warnings require independent environment review                 |
| T12 | Information disclosure   | Deleted data survives in a secondary system                      | Immediate raw deletion, 24-hour hard deadline, seven-day redacted retention, deletion sweeper/audit evidence, documented backup lag                                                                                                                                      | Production backup erasure and restore drills belong to WP-7.4                                       |

## Security invariants

1. No private route resolves an object before verified identity and workspace ownership; uploads also
   require a verified email claim.
2. No credentialed browser mutation is accepted without the configured exact origin.
3. No raw upload is read beyond the configured byte cap or treated as a compressed archive.
4. No external provider dispatch occurs before typed validation, outbound privacy scanning, budget
   reservation, and a fresh check that the dataset's owner agreed to it.
5. No free-form ticket content, prompt, filename, secret, or raw exception enters telemetry or audit
   evidence.
6. No public export downloads automatically or represents an active production workflow.
7. No CI action or security-scanner image is referenced through a movable tag.

## Review cadence and change triggers

Repeat this review before public access, after any authentication or model-provider change, when a
new external connector or upload type is introduced, after a confirmed high/critical dependency
finding, and at least once per production release. A material boundary change requires a new ADR.

## Out-of-scope items that remain release gates

WP-7.2 does not claim production readiness. Legal/privacy documents, cloud IAM and network policy,
backup/restore evidence, incident runbooks, accessibility, and deployed penetration testing remain
in WP-7.3 through WP-7.5.
