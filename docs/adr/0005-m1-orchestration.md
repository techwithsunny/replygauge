# ADR-0005: Temporary M1 runner and Temporal migration boundary

- Status: Accepted
- Date: 2026-08-17
- Scope: WP-0.2; M1 through M5 sequencing

## Context

The target architecture uses Temporal for durable execution, retries, cancellation, and crash recovery. The M1 sample slice has only immutable synthetic input, deterministic local operations, no model calls, and no user-visible long-running side effects. Implementing production workflows before the domain contracts and activity boundaries exist would slow the first vertical slice and encourage workflow code to own business logic.

Later packets add private uploads, provider calls, budgets, and deletion deadlines. Those operations cannot rely on a request process staying alive, even before the complete Temporal migration scheduled for WP-5.1.

## Decision

1. Define an application-owned `EvaluationRunner` port in WP-0.3. It accepts a versioned run configuration, exposes observable state and cancellation, and invokes small typed activity services. Domain results and state transitions do not import Temporal types.
2. M1 uses an in-process deterministic implementation. It runs synthetic work after the API has accepted the request, persists each transition/result through repositories, and supports deterministic test doubles. It must not claim crash recovery.
3. Activity services are written as idempotent boundaries using the specification fingerprint shape. They receive identifiers rather than entire datasets and return persistable typed results.
4. The in-process runner may remain the pre-beta implementation through M4, but private raw-file deletion, expiry deadlines, and overdue cleanup use durable database records plus an independently scheduled sweeper beginning in M2. A process crash must not erase a deletion obligation.
5. WP-5.1 adds a Temporal adapter for `EvaluateDatasetWorkflow`, maps activity services to Temporal activities, and introduces retry policies, timeouts, heartbeats, worker recovery, cancellation, and terminal failure handling. Business calculations and public API contracts stay unchanged.
6. No public beta or production deployment may process private evaluations until the Temporal adapter, worker-restart tests, idempotency tests, cleanup recovery, and dead-letter behavior pass their release gate.
7. Temporal's local development server stays in Docker Compose so the migration target is continuously available, but it does not imply that a ResolveLab workflow is registered before WP-5.1.

## Consequences

### Positive

- M1 validates the user journey and domain contracts with less infrastructure code.
- Deterministic sample tests are fast and do not require a running workflow service.
- Activity and orchestration ports prevent Temporal SDK types from spreading through business logic.
- Deletion deadlines become durable before the full evaluation workflow does.

### Costs and risks

- A pre-M5 process crash can interrupt an evaluation and require the user to restart it.
- Two runner adapters must be tested during migration.
- Developers must resist adding provider calls, file mutations, or retry loops directly to the in-process runner.
- Persisted state and activity idempotency need to be designed early even though full recovery arrives later.

## Alternatives considered

- **Use Temporal for M1:** closest to the target architecture, but adds workflow/replay constraints before the sample domain has stabilized and is disproportionate for deterministic synthetic work.
- **Run all work in the HTTP request handler:** rejected because it couples timeouts, cancellation, and API availability to evaluation execution.
- **Add Celery, ARQ, or a database queue first:** rejected because it creates another production dependency and a throwaway orchestration model before Temporal.
- **Delay all durable deletion until M5:** rejected because raw upload deadlines become a privacy obligation in M2.

## Specification alignment

This is a deliberate sequencing deviation from the Temporal target in [section 10.1](../spec.md#101-technology-choices) and the durable workflow in [section 11](../spec.md#11-evaluation-workflow). It follows the specification's risk mitigation to ship the sample slice first and the roadmap's explicit Temporal delivery in [WP-5.1](../roadmap.md#wp-51--temporal-workflows). The deviation ends before public beta and is registered in the [ADR index](README.md#specification-deviations).

## Revisit trigger

Move Temporal earlier if M1 gains external side effects, work exceeds normal request/process lifetimes, restart recovery becomes a test requirement, or cancellation cannot be implemented safely. Revalidate the port before WP-2.2, WP-4.1, and WP-5.1.

## References

- [Temporal workflow execution](https://docs.temporal.io/workflow-execution)
- [Temporal durable execution](https://docs.temporal.io/encyclopedia/durable-execution)
- [Temporal failure detection](https://docs.temporal.io/encyclopedia/detecting-workflow-failures)
