"""Run-budget and workspace-quota invariants."""

from decimal import Decimal
from uuid import UUID

import pytest
from resolvelab_api.model_gateway import (
    BudgetRejectionCode,
    BudgetReservation,
    BudgetReservationRejected,
    InMemoryBudgetLedger,
)

WORKSPACE_ID = UUID("10000000-0000-4000-8000-000000000001")
RUN_A = UUID("20000000-0000-4000-8000-000000000001")
RUN_B = UUID("20000000-0000-4000-8000-000000000002")


def fingerprint(value: str) -> str:
    return value * 64


def reserve(
    ledger: InMemoryBudgetLedger,
    *,
    run_id: UUID,
    request_fingerprint: str,
    estimate: str,
    run_limit: str = "1.00",
    workspace_limit: str = "5.00",
) -> BudgetReservation:
    return ledger.reserve(
        workspace_id=WORKSPACE_ID,
        run_id=run_id,
        request_fingerprint=request_fingerprint,
        estimated_cost_usd=Decimal(estimate),
        run_limit_usd=Decimal(run_limit),
        workspace_daily_limit_usd=Decimal(workspace_limit),
    )


def test_reservation_prevents_parallel_dispatch_beyond_run_budget() -> None:
    ledger = InMemoryBudgetLedger()
    first = reserve(
        ledger,
        run_id=RUN_A,
        request_fingerprint=fingerprint("a"),
        estimate="0.60",
    )
    totals = ledger.settle(reservation=first, actual_cost_usd=Decimal("0.40"))

    with pytest.raises(BudgetReservationRejected) as rejected:
        reserve(
            ledger,
            run_id=RUN_A,
            request_fingerprint=fingerprint("b"),
            estimate="0.70",
        )

    assert rejected.value.code is BudgetRejectionCode.RUN_BUDGET_EXHAUSTED
    assert rejected.value.used_or_reserved_usd == Decimal("0.400000")
    assert totals.run_cost_usd == Decimal("0.400000")


def test_workspace_daily_quota_spans_multiple_runs() -> None:
    ledger = InMemoryBudgetLedger()
    first = reserve(
        ledger,
        run_id=RUN_A,
        request_fingerprint=fingerprint("c"),
        estimate="0.70",
        workspace_limit="1.00",
    )
    ledger.settle(reservation=first, actual_cost_usd=Decimal("0.60"))

    with pytest.raises(BudgetReservationRejected) as rejected:
        reserve(
            ledger,
            run_id=RUN_B,
            request_fingerprint=fingerprint("d"),
            estimate="0.50",
            workspace_limit="1.00",
        )

    assert rejected.value.code is BudgetRejectionCode.WORKSPACE_DAILY_QUOTA_EXHAUSTED
    assert rejected.value.used_or_reserved_usd == Decimal("0.600000")


def test_failed_pre_dispatch_reservation_can_be_retried_without_spend() -> None:
    ledger = InMemoryBudgetLedger()
    reservation = reserve(
        ledger,
        run_id=RUN_A,
        request_fingerprint=fingerprint("e"),
        estimate="0.80",
    )
    ledger.release(reservation=reservation)

    retry = reserve(
        ledger,
        run_id=RUN_A,
        request_fingerprint=fingerprint("e"),
        estimate="0.80",
    )
    totals = ledger.settle(reservation=retry, actual_cost_usd=Decimal("0.25"))

    assert retry.reservation_id == reservation.reservation_id
    assert totals.run_cost_usd == Decimal("0.250000")


def test_actual_cost_cannot_exceed_pre_dispatch_reservation() -> None:
    ledger = InMemoryBudgetLedger()
    reservation = reserve(
        ledger,
        run_id=RUN_A,
        request_fingerprint=fingerprint("f"),
        estimate="0.20",
    )

    with pytest.raises(ValueError, match="exceeds"):
        ledger.settle(reservation=reservation, actual_cost_usd=Decimal("0.21"))
