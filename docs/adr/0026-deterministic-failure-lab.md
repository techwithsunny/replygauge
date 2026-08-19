# ADR-0026: Deterministic public failure lab

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-5.5

## Context

ResolveLab must demonstrate how it behaves under failure without making the public sample depend on
an unstable provider, terminating a real worker, or accepting arbitrary failure payloads. The lab
also needs user-visible retry evidence that is safe to display and stable enough for CI.

## Decision

1. The public lab exposes a closed seven-scenario enum: dependency unavailable, malformed JSON,
   timeout, rate limit, insufficient confidence, storage error, and worker termination.
2. Scenarios are declarative plans executed by an account-free retry state machine. They make no
   network, database, storage, model, or Temporal call and accept no ticket input.
3. Every response is explicitly marked `injected` and `synthetic_only` and has a deterministic UUID
   derived from the scenario and contract version.
4. The response contains only activity name, attempt, bounded delay, safe error class, fallback,
   outcome class, and expected terminal run state. It cannot contain free-form exception messages,
   ticket fields, prompts, filenames, or object keys.
5. Required steps can terminate the simulated run; optional/model steps return partial results or
   human review; worker termination resumes on a second attempt without a duplicate result.
6. The public UI always labels the result as an injected simulation and shows attempts, delays,
   fallback, and terminal outcome. It does not imply that a live dependency was disrupted.
7. CI parametrically verifies every scenario's retry count, fallback, and terminal state, plus the
   closed public contract and content-free response.

## Consequences

The portfolio can explain failure policy repeatably without creating operational risk or flaky tests.
The simulation demonstrates the configured contract, not a live chaos experiment, so worker-restart
and idempotency integration tests remain separate evidence for the real Temporal boundary.

## Alternatives considered

- Killing the shared local worker from a public endpoint was rejected because it is unsafe and can
  disrupt unrelated runs.
- Accepting an arbitrary exception name or delay was rejected because it creates an unbounded public
  input and telemetry surface.
- Calling deliberately failing external services was rejected because it adds cost, nondeterminism,
  and data-egress risk.
- Showing only a static diagram was rejected because it would not exercise an API contract or let CI
  prove terminal behavior.

## Specification alignment

This implements specification section 8.7 and WP-5.5 while retaining the real retry, crash recovery,
idempotency, and dead-letter integration evidence from WP-5.1 and WP-5.2.

## Revisit trigger

Revisit when a retry policy changes, when a new external dependency is introduced, or before adding
an authenticated operator-only chaos environment.

## References

- [ADR-0022](0022-temporal-workflow-boundary.md)
- [ADR-0023](0023-idempotency-and-dead-letters.md)
- [ADR-0025](0025-application-telemetry-boundary.md)
