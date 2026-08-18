# ADR-0024: Atomic budget reservations and public-sample admission

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-5.3

## Context

Per-call price checks alone cannot enforce a run budget when several workers dispatch in parallel.
Reading the current spend and writing a provider request in separate transactions permits each worker
to observe the same remaining balance. A successful retry must also reuse the original usage record.
The anonymous sample must remain free, deterministic, cached, and rate-limited without retaining raw
IP addresses or requiring an external cache service.

## Decision

1. Before provider dispatch, the gateway computes a conservative maximum call cost and creates an
   atomic PostgreSQL reservation. A workspace-scoped advisory transaction lock serialises the run and
   daily-quota decision across workers.
2. Admission uses the lower of the immutable run ceiling and the request's declared run ceiling. It
   also applies the workspace's daily cost quota. A rejected reservation sends no provider request.
3. The ledger settles a reservation with normalised actual usage. `evaluation_runs.cost_used_usd`,
   model-call usage, and settled reservations reconcile to six decimal places. Released reservations
   do not consume budget and may be retried with the same request fingerprint.
4. A duplicate successful request returns the persisted result and reconciles any reservation left
   pending by a crash. A reservation without a corresponding result blocks duplicate dispatch and
   requires retry/operator resolution rather than risking duplicate spend.
5. Budget exhaustion is a typed, safe result class. Callers can present partial results and the reason
   (`run_budget_exhausted` or `workspace_daily_quota_exhausted`) without exposing provider messages.
6. The public synthetic sample has a shared aggregate-only PostgreSQL cache in the normal application
   configuration. A fixed-window rate limit uses a salted SHA-256 client-identity hash; raw IP
   addresses are never stored. Tests may use the deterministic in-memory implementation.
7. Rate-limit identity deliberately uses the directly observed client address in this packet.
   Trusted-proxy parsing, concurrent-run admission, verified-email gates, and the public kill switch
   remain WP-7.2 work.

## Consequences

### Positive

- Parallel workers cannot reserve more than the remaining run or workspace allowance.
- Retries do not create a second logical charge.
- Sample traffic avoids repeated computation and has an account-free local implementation.
- Users receive a stable explanation when a run stops with partial output.

### Costs and risks

- Reservations add one short database transaction before and after a model call.
- A crash between settlement and result persistence intentionally blocks automatic redispatch; this
  favours cost safety and needs an operator reconciliation path in later operations work.
- Fixed-window limits are intentionally simple and can allow a boundary burst.
- Proxy-aware client identity must be configured before public deployment.

## Alternatives considered

- **Check only `evaluation_runs.cost_used_usd`:** rejected because parallel workers can race.
- **Charge after the provider call:** rejected because it detects overspend too late.
- **Redis or a hosted rate-limit service:** deferred; PostgreSQL is already durable and avoids another
  paid dependency for initial scale.
- **Store raw IP addresses:** rejected as unnecessary personal data.
- **Do not cache the sample:** rejected because deterministic public work should not consume repeated
  compute or create an abuse multiplier.

## Specification alignment

This implements FR-039 and FR-042, the cost reconciliation public-beta gate, and WP-5.3. The
remaining WP-7.2 abuse controls are explicitly deferred rather than implied complete.

## Revisit trigger

Revisit when multiple API regions make one PostgreSQL clock/lock boundary unsuitable, when measured
contention affects run latency, before trusting forwarded client headers, or when public traffic
justifies a sliding-window/distributed limiter.
