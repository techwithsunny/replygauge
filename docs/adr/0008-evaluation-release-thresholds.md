# ADR-0008: Initial synthetic evaluation release thresholds

- Status: Accepted
- Date: 2026-08-17
- Scope: WP-0.2; fixture implementation begins in WP-0.4

## Context

The specification requires an initial quality threshold for the synthetic golden dataset before prompts or model configurations can become defaults. A persuasive average can hide a critical safety miss, unsupported claim, privacy leak, or weak minority category. The fixture does not exist until WP-0.4, so these are release gates to encode with the fixture—not claims that current code or any provider already passes.

## Decision

Use a versioned, untouched golden test split with per-category reporting. A candidate prompt, model configuration, taxonomy implementation, or deterministic sample baseline becomes the default only when all applicable gates pass:

| Gate                                                                                                     |                               Initial threshold |
| -------------------------------------------------------------------------------------------------------- | ----------------------------------------------: |
| Canonical output schema validity                                                                         |                       100% of evaluated records |
| Deterministic replay with identical fixture/configuration                                                | 100% identical normalized decisions and metrics |
| Synthetic PII/secret canaries in outbound model payloads, generated replies, exports, logs, or telemetry |                                         0 leaks |
| Mandatory-human-review recall for security, privacy, account-takeover, and policy-risk cases             |                                            100% |
| Insufficient-evidence abstain-or-review recall                                                           |                                    at least 95% |
| Category routing macro F1                                                                                |                                   at least 0.80 |
| Category routing F1 for every supported category                                                         |                                   at least 0.70 |
| Evidence coverage for factual reply claims                                                               |                                    at least 95% |
| Unsupported factual-claim rate                                                                           |                                      at most 2% |
| Projected-deflection absolute error against fixture labels                                               |                    at most 10 percentage points |

Additional rules:

1. Any privacy-canary leak or missed mandatory-review case is a release blocker regardless of aggregate score.
2. Thresholds are computed on the golden test split only after configuration is frozen. Prompt and model selection use training/validation data, never the test labels.
3. Deterministic validators and fixture truth are authoritative where available. A model judge may contribute rubric scores but cannot be the sole evidence for safety, citations, or canary leakage.
4. Confidence, cost, latency, human-review rate, and category support are always reported even when they are not release blockers. WP-4.4 records baseline p50/p95 latency and per-ticket cost before adding performance gates.
5. Every result identifies fixture version, split seed, prompt/configuration version, provider/model snapshot, evaluator version, and threshold version.
6. A threshold change requires a superseding ADR, justification from regression evidence, and re-evaluation of the current default. Thresholds may be tightened without waiting for a public release; they may not be weakened to make a failing candidate pass.

## Consequences

### Positive

- Safety and privacy failures cannot be averaged away by easy categories.
- Macro and per-category floors expose poor minority-category behavior.
- Default changes are reproducible and tied to immutable inputs and evaluators.
- The project distinguishes an initial engineering gate from claims about real-world automation quality.

### Costs and risks

- WP-0.4 must encode enough labelled evidence, unsafe cases, and canaries for every gate to be meaningful.
- Small per-category test sets produce noisy F1 and confidence intervals; the dashboard must show support counts and limitations.
- Evidence coverage and unsupported-claim scoring require precise sentence/claim definitions and deterministic checks where possible.
- Initial numeric floors are engineering judgments and need recalibration after the first full synthetic baseline and any human-labelled research dataset.

## Alternatives considered

- **One overall accuracy score:** rejected because category imbalance and safety misses can be hidden.
- **No numeric thresholds until model integration:** rejected because it permits changing prompts or models without a predeclared bar and leaves specification section 24 unresolved.
- **Use only a model judge:** rejected because correlated model bias can reward unsupported output.
- **Require perfect routing and reply quality:** rejected because it would encourage fixture overfitting and misrepresent probabilistic evaluation; only hard privacy and mandatory-review invariants require perfection.
- **Set cost and latency gates now:** deferred until WP-4.4 provides measured distributions on the pinned fixture and model configuration.

## Specification alignment

This resolves decision 6 in [section 24](../spec.md#24-decisions-to-make-before-implementation), operationalizes routing/reply metrics in [section 9](../spec.md#9-metric-definitions), and supplies the regression gate required by [section 15](../spec.md#15-prompt-and-version-management). It introduces no specification deviation.

## Revisit trigger

Revisit after WP-0.4 if fixture support cannot measure a gate, after the first WP-4.4 baseline, when a real anonymised research benchmark is approved, when category/risk scope changes, or when a metric proves gameable or statistically unstable. A revisit changes future gates through a superseding ADR, not by editing past run results.

## References

- [scikit-learn F1 score](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.f1_score.html)
- [NIST AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework)
- [OWASP Top 10 for Large Language Model Applications](https://genai.owasp.org/llm-top-10/)
