# ADR-0003: Model provider and gateway boundary

- Status: Accepted
- Date: 2026-08-17
- Scope: WP-0.2; gateway implementation begins in WP-4.1

## Context

ReplyGauge needs embeddings and constrained language-model outputs, but its domain contracts, budgets, privacy controls, and evaluation history must not depend on one provider's SDK. The synthetic demo must work without an API key or paid call. Uploaded text is sensitive even after redaction, and a provider's default retention behavior may be broader than ReplyGauge's own retention window.

## Decision

1. Define a provider-neutral model gateway as a domain port with typed operations such as embedding a redacted batch, naming a category, drafting an evidence-backed reply, and judging a reply. Arbitrary prompt execution is not part of the public or domain interface.
2. Internal requests include operation name, prompt/configuration version, JSON Schema, budget ceiling, timeout, idempotency fingerprint, and already-redacted input. Internal responses contain normalized output, token/usage data, latency, provider/model identifiers, refusal state, and safe error classes.
3. Provider SDK types, request shapes, retries, and exceptions remain inside adapters. The gateway performs the final secret/PII scan, schema validation, usage accounting, deadline enforcement, and redacted telemetry.
4. A deterministic fake adapter is the default for local development, CI, M1, and failure tests. It performs no network calls.
5. OpenAI is the first planned production adapter. Text generation uses the Responses API with Structured Outputs and `store: false`; embeddings use the embeddings endpoint. ReplyGauge will not use provider-hosted conversation state, files, vector stores, or remote tools for ticket processing.
6. The exact model snapshots are configuration chosen and pinned by WP-4.1 evaluation, not imported into domain types. A model or prompt version cannot become default until ADR-0008's applicable gates pass.
7. The anonymous public sample has a hard model budget of **$0 per run** and uses deterministic or precomputed outputs. For authenticated private evaluation, the initial configurable hard ceiling is **$1.00 per run**, subject to a lower evidence-based default after WP-4.4; budget exhaustion returns partial results rather than overspending.
8. `store: false` is mandatory but is not represented as zero data retention. Before any real uploaded data is sent, the owner must approve the provider, region, data-processing terms, and documented retention. Zero Data Retention or EU data residency is treated as an eligibility-dependent enhancement, not an assumption.

## Consequences

### Positive

- Local work and the public sample remain deterministic, repeatable, and free.
- Provider replacement does not change application contracts or historical run records.
- Privacy, schema validation, budgets, retries, and accounting have one enforceable boundary.
- Model snapshot changes are evaluated rather than silently inherited from provider aliases.

### Costs and risks

- The gateway adds adapter and conformance-test work.
- Normalization may hide useful provider features unless the domain operation is deliberately extended.
- OpenAI's standard abuse-monitoring retention can exceed ReplyGauge's primary-data retention; this must be disclosed and gated before private use.
- A $1.00 ceiling is a safety limit, not a cost estimate or promise, and needs recalibration against real token/latency measurements on synthetic data.

## Alternatives considered

- **Use provider SDK types throughout the worker:** faster initially, but creates lock-in and makes privacy, retry, and accounting behavior inconsistent.
- **Anthropic, Google, or Azure OpenAI as the first adapter:** all remain viable behind the port; OpenAI is selected first because its current APIs cover structured generation and embeddings with one provider surface.
- **Self-host an open model:** improves data control but adds model serving, capacity, security, and quality-evaluation work outside the first-release budget.
- **Paid live calls in the public sample:** rejected because cache misses, abuse, or traffic spikes could produce uncontrolled cost and non-deterministic portfolio results.
- **Provider-hosted file/vector state:** rejected because it creates additional retention and deletion surfaces that ReplyGauge does not need initially.

## Specification alignment

This decision implements the gateway requirements in [section 14](../spec.md#14-model-gateway-contract), prompt immutability in [section 15](../spec.md#15-prompt-and-version-management), and public-demo cost mitigation in [section 23](../spec.md#23-risks-and-mitigations). It introduces no specification deviation.

## Revisit trigger

Revisit before WP-4.1 if provider capabilities, pricing, regional processing, or retention materially change; if synthetic benchmarks favor another provider; if the $1.00 ceiling prevents a representative held-out evaluation; or if a second adapter reveals that the port encodes provider-specific assumptions.

## References

- [OpenAI Responses API migration guidance](https://developers.openai.com/api/docs/guides/migrate-to-responses)
- [OpenAI Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
- [OpenAI API data controls and retention](https://developers.openai.com/api/docs/guides/your-data)
- [OpenAI embeddings guide](https://developers.openai.com/api/docs/guides/embeddings)
