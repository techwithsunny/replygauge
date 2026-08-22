# ADR-0022: Temporal workflow and identifier-only activity boundary

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-5.1

## Context

ReplyGauge's pre-M5 sample runner and domain services intentionally kept orchestration behind an
application-owned interface. Private evaluation eventually includes multi-minute computation, external
calls, deletion obligations, and user cancellation, so an API process cannot safely own its lifetime.
The specification requires Temporal recovery, explicit activity policies, and histories that do not
contain ticket payloads.

## Decision

1. Register `EvaluateDatasetWorkflow` on the versioned `resolvelab-evaluations-v1` task queue. Its
   deterministic sequence matches specification section 11.
2. Persist only run, workspace, dataset, configuration, stage, prerequisite-result, and final-result
   identifiers in workflow inputs and outputs. Ticket text, prompts, model responses, filenames, and
   provider payloads are forbidden from workflow history.
3. Keep domain calculations behind an `EvaluationStageExecutor` protocol. The Temporal activity owns
   lifecycle behavior and returns one immutable result reference; it does not own scoring or reply
   logic. The local identifier executor validates this seam without changing existing domain results.
4. Give every activity a start-to-close timeout. Local and transient work receives at most three
   exponentially backed-off attempts; model work receives one retry with the same logical input;
   validation and privacy stages do not retry. Validation, privacy, and budget failures are always
   non-retryable.
5. Heartbeat long-running activities with identifiers only. Workflow cancellation uses prompt
   `TRY_CANCEL` semantics, so no later expensive activity is scheduled while the active activity is
   asked to stop.
6. Run the Temporal worker beside the existing liveness server and retention sweeper. Local and CI
   integration tests stop a worker during an active run, start a replacement, cancel an expensive
   stage, and inspect history safety.
7. Keep the public fixture route in-process and deterministic. Temporal is the durable control plane
   for unified private evaluation runs; exposing that start route waits for the idempotent persistence
   records in WP-5.2.

## Consequences

### Positive

- Evaluation control state survives API and worker process loss.
- Workflow replay remains deterministic because computation and I/O stay in activities.
- Cancellation prevents additional expensive stages from starting.
- Retry and timeout behavior is reviewable as code rather than implicit provider behavior.
- Histories remain useful for operations without becoming another private-data store.

### Costs and risks

- Local integration tests need the pinned Temporal container and take longer than unit tests.
- Activity implementations must heartbeat while doing long work and honor task cancellation.
- The identifier executor is orchestration plumbing, not a claim that unimplemented export packets now
  produce artifacts.
- Database uniqueness, usage reconciliation, and terminal dead-letter persistence remain required in
  WP-5.2 before the private start route is enabled.

## Alternatives considered

- **Keep the in-process runner:** rejected for private runs because worker failure would lose progress.
- **Put ticket payloads in workflow input:** rejected because Temporal history is durable and visible to
  operators.
- **Use one unlimited retry policy:** rejected because privacy, validation, budgets, and billable model
  work have different safety and cost consequences.
- **Wait for activity cancellation before closing the workflow:** rejected because a stalled activity
  could make the user-visible cancellation hang; prompt cancellation closes the workflow and stops new
  scheduling while heartbeats deliver the activity cancellation request.

## Specification alignment

This implements the durable workflow and retry matrix in [sections 11 and 11.1](../spec.md#11-evaluation-workflow),
the workflow privacy boundary in [section 11](../spec.md#11-evaluation-workflow), and WP-5.1. It closes
the time-bounded orchestration deviation recorded by ADR-0005 for private evaluation control flow;
database idempotency and terminal failure persistence close in WP-5.2.

## Revisit trigger

Revisit when a stage needs a child workflow, when history size approaches operational limits, when a
provider requires retry hints beyond Temporal's policy, or before task-queue version migration in
production.

## References

- [Temporal Python SDK](https://github.com/temporalio/sdk-python)
- [Temporal Python workflow API](https://python.temporal.io/temporalio.workflow.html)
- [Temporal error-handling guidance](https://docs.temporal.io/develop/python/best-practices/error-handling)
