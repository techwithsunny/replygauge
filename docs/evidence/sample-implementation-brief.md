# ReplyGauge implementation brief

> Aggregate-only export. No ticket text or ticket examples are included.

## Executive recommendation

Answer repetitive product how-to questions from checked-in knowledge references, with confidence gates and a human-review fallback.

Proceed only as a bounded, human-observed pilot. The held-out candidate assessment is **passed** under the recorded configuration; this synthetic result is not production proof.

## Identifier ledger

| Identifier | Value |
| --- | --- |
| Run ID | `0bbf952d-b447-5770-9291-c8c577ce60ae` |
| Dataset ID | `698754fb-9aff-53ee-91e7-d55b6a426ac4` |
| Dataset SHA-256 | `sha256:bef0d43a64e32b1ac63ec4744191bb412844dc208009145394518f22a0183466` |
| Split seed | `20260817` |
| Code revision | `eb6964a008e5` |
| Run configuration version | `1.0.0` |
| Prompt versions | None (deterministic baseline; zero model calls) |
| Model configuration ID | `deterministic-no-model` |
| Threshold configuration ID | `sample-baseline-v1` |
| Workflow candidate ID | `1441e4a6-c5e8-539d-98dc-b2297668b4d1` |
| Workflow candidate version | `1.0.0` |
| Fixture version | `1.0.0` |
| Methodology version | `1.0.0` |
| Brief template version | `1.0.0` |

## Dataset and method

The evaluation uses **300** synthetic tickets and a deterministic stratified split: 210 train, 45 validation, and 45 held-out test tickets.

Orchestration: `deterministic_in_process`. Model calls: **0**. Timing basis: `deterministic_estimate`.

## Ranked categories

| Rank | Category | Tickets | Train | Validation | Test | Treatment | Review | Risks |
| ---: | --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| 1 | Password and access issues | 72 | 50 | 11 | 11 | `draft_reply` | policy-gated | account_ownership, identity |
| 2 | Integration configuration | 60 | 42 | 9 | 9 | `enrichment` | policy-gated | none |
| 3 | Invoice questions | 54 | 38 | 8 | 8 | `draft_reply` | policy-gated | none |
| 4 | Product how-to | 48 | 34 | 7 | 7 | `auto_resolution_candidate` | policy-gated | none |
| 5 | Cancellation and refund requests | 36 | 25 | 5 | 6 | `human_only` | mandatory | refund, billing_dispute |
| 6 | Suspected security issues | 30 | 21 | 5 | 4 | `human_only` | mandatory | security, sensitive_data |

## Proposed pilot workflow

Treatment: `auto_resolution_candidate`.

| Step | Activity | Required evidence | Timeout (seconds) | Error path | Approval |
| ---: | --- | --- | ---: | --- | --- |
| 1 | `identify_category` | aggregate_pattern | 10 | `human_review` | threshold-gated |
| 2 | `retrieve_knowledge` | knowledge_item | 10 | `human_review` | threshold-gated |
| 3 | `prepare_supported_reply` | redacted_ticket, knowledge_item | 20 | `human_review` | threshold-gated |

### Reasons to test

- The category is repetitive in the synthetic fixture.
- Held-out tickets contain checked-in knowledge references.
- The proposed flow does not perform account or billing actions.

### Reasons to constrain

- Any missing knowledge reference must route to human review.
- Synthetic evaluation does not establish production accuracy.

## Quality, cost, latency, and review metrics

Values below reproduce the results API contract without recalculation.

| Metric | Value | Unit | Status | Sample size | Definition | Formula |
| --- | ---: | --- | --- | ---: | --- | --- |
| `projected_deflection` | 0.16 | `ratio` | `estimated` | 300 | `1.0.0` | candidate category share multiplied by held-out safe decision accuracy |
| `quality` | 1.0 | `score` | `measured` | 7 | `1.0.0` | held-out tickets meeting evidence and historical resolution checks divided by held-out candidate tickets |
| `cost` | 0.0 | `usd` | `measured` | 0 | `1.0.0` | sum of model-provider charges; this deterministic baseline makes no model calls |
| `latency` | 33.0 | `milliseconds` | `heuristic` | 0 | `1.0.0` | sum of deterministic local activity estimates; excludes provider and network time |
| `human_review_rate` | 0.84 | `ratio` | `estimated` | 300 | `1.0.0` | one minus projected deflection; all non-candidate tickets remain human reviewed |

## Assumptions and limitations

- Results describe a checked-in synthetic fixture, not production support traffic.
- Deflection and human-review rates are projections from one baseline candidate.
- Latency is a deterministic local estimate and excludes provider or network time.
- No model provider is called in this milestone.
- The export contains aggregate results only; no ticket examples are included.
- Production rollout requires a fresh evaluation on privacy-approved data.

## Reliability controls

- Evidence gate: minimum coverage `0.9`.
- Confidence gate: minimum score `0.95`.
- Missing evidence, timeout, or validation failure routes to human review.
- Activity timeouts are bounded and the workflow performs no account or billing action.
- Run, dataset, code, prompt, model, threshold, and workflow identifiers are pinned above.

## Rollout plan

1. Reproduce the offline baseline and review every configuration identifier.
2. Run a shadow evaluation on privacy-approved data with no customer-visible action.
3. Pilot draft suggestions behind mandatory human approval and monitor every metric.
4. Consider restricted automation only after agreed quality, review, cost, and latency gates pass.
5. Stop and revert to human-only handling if a gate regresses or evidence becomes unavailable.

## Risk register

| Risk | Control | Residual decision |
| --- | --- | --- |
| Synthetic-to-production distribution shift | Re-evaluate on privacy-approved data and compare held-out metrics | Product owner approval required |
| Unsupported or stale evidence | Enforce evidence and confidence gates; abstain to human review | Support owner reviews knowledge freshness |
| Sensitive or action-taking categories | Keep security, identity, refund, and billing-dispute risks human controlled | Security and operations approval required |
| Cost or latency regression | Enforce the recorded budget and operational gates; pause on breach | Engineering owner sets production limits |

---

Generated deterministically by ReplyGauge from the recorded results contract.
