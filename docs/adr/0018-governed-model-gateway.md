# ADR-0018: Governed provider-neutral model gateway

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-4.1

## Context

ResolveLab needs structured model operations without allowing provider SDKs, arbitrary prompts,
private payloads, duplicate spend, malformed output, or changing provider pricing shapes to leak into
domain code. Local development and the public sample must remain deterministic and free. No provider,
region, retention agreement, billable API, or production model has been approved yet.

## Decision

1. The gateway exposes four typed operations: category naming, workflow-candidate proposal,
   evidence-backed reply, and independent reply judging. Each operation has a strict input and output
   model; arbitrary prompt execution is not part of the interface.
2. Prompts are immutable versioned JSON assets. Their content hash, semantic version, output schema,
   token ceiling, timeout ceiling, and change note are persisted with successful calls.
3. The gateway renders the prompt internally and applies the final PII/secret scan immediately before
   dispatch. A finding is non-retryable and no provider call or result persistence occurs.
4. Provider adapters receive only provider-neutral request types. The gateway enforces the configured
   deadline, token ceiling, schema, and call budget; normalises token usage, latency, and USD cost; and
   persists no prompt or raw provider response.
5. The request fingerprint binds the run, activity, operation, typed input, prompt content,
   configuration, timeout, and token ceiling. A duplicate returns the persisted typed result and
   original cost without dispatching again.
6. Malformed output gets one deterministic JSON repair attempt. If schema validation still fails, the
   gateway makes one fresh provider call with safe field-path feedback. A second invalid result fails
   without entering the domain database.
7. A deterministic network-free fake is the only configured adapter in this packet. Its rate is zero
   by default, and its reply/judge operations abstain rather than fabricate quality.
8. `model_calls.run_id` remains an indexed identifier without an evaluation-run foreign key until
   WP-5.1 makes gateway calls activities inside the durable run lifecycle.

## Consequences

Domain code is insulated from provider SDKs and receives only validated contracts. Retry accounting
includes every attempt, and idempotency prevents repeated logical cost. The fake proves the boundary
but does not establish external-provider compatibility, model quality, or production pricing.

No production adapter will be enabled until the owner explicitly approves the provider, model,
region, terms, retention posture, purpose, and expected recurring cost. That approval must also
authorize any new production dependency and billable API key.

## Alternatives considered

- **Expose a generic prompt method:** rejected because it bypasses version, schema, budget, and
  product-purpose controls.
- **Trust structured-output mode without local validation:** rejected because provider success does
  not make a response a valid domain object.
- **Store raw prompts/responses for debugging:** rejected because they can contain redacted ticket
  text and create an unnecessary privacy and deletion surface.
- **Install a production provider SDK now:** rejected because no provider or cost has been approved
  and the packet can prove its architecture with the fake.

## Specification alignment

This implements the WP-4.1 acceptance criteria and sections 14–15 of the specification while
retaining ADR-0003's account-free local/public path.

## Revisit trigger

Revisit before enabling any external provider, when WP-5.1 supplies durable activity identity, when
WP-5.3 adds run/workspace budget reservation, or when conformance testing adds a second adapter.

## References

- [WP-4.1](../roadmap.md#wp-41--model-gateway)
- [ADR-0003](0003-model-provider-and-gateway.md)
- [Model gateway contract](../spec.md#14-model-gateway-contract)
