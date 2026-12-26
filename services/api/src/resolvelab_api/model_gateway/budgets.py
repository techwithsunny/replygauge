"""Atomic model-call budget reservations and workspace quota enforcement."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace
from decimal import Decimal
from enum import StrEnum
from threading import Lock
from typing import Any, Protocol
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from psycopg import connect
from psycopg.rows import dict_row
from resolvelab_worker.telemetry import Telemetry, inert_telemetry, workspace_hash

MONEY_QUANTUM = Decimal("0.000001")
DEFAULT_SITE_DAILY_LIMIT_USD = Decimal(1)


class BudgetRejectionCode(StrEnum):
    RUN_BUDGET_EXHAUSTED = "run_budget_exhausted"
    WORKSPACE_DAILY_QUOTA_EXHAUSTED = "workspace_daily_quota_exhausted"
    SITE_DAILY_LIMIT_REACHED = "site_daily_limit_reached"
    RESERVATION_IN_PROGRESS = "reservation_in_progress"
    ACCOUNTING_MISMATCH = "accounting_mismatch"


class BudgetReservationRejected(RuntimeError):
    """Safe, structured rejection raised before a provider request is dispatched."""

    def __init__(
        self,
        code: BudgetRejectionCode,
        *,
        limit_usd: Decimal,
        used_or_reserved_usd: Decimal,
    ) -> None:
        super().__init__(code.value)
        self.code = code
        self.limit_usd = _money(limit_usd)
        self.used_or_reserved_usd = _money(used_or_reserved_usd)


@dataclass(frozen=True, slots=True)
class BudgetReservation:
    reservation_id: UUID
    workspace_id: UUID
    run_id: UUID
    request_fingerprint: str
    reserved_cost_usd: Decimal


@dataclass(frozen=True, slots=True)
class BudgetTotals:
    run_cost_usd: Decimal
    workspace_daily_cost_usd: Decimal


class BudgetLedger(Protocol):
    def reserve(
        self,
        *,
        workspace_id: UUID,
        run_id: UUID,
        request_fingerprint: str,
        estimated_cost_usd: Decimal,
        run_limit_usd: Decimal,
        workspace_daily_limit_usd: Decimal,
        ticket_id: UUID | None = None,
    ) -> BudgetReservation: ...

    def settle(
        self, *, reservation: BudgetReservation, actual_cost_usd: Decimal
    ) -> BudgetTotals: ...

    def release(self, *, reservation: BudgetReservation, spent_usd: Decimal = Decimal(0)) -> None:
        """Free a failed request for a retry, keeping any money it spent on the books."""
        ...

    def reconcile_cached(
        self,
        *,
        workspace_id: UUID,
        run_id: UUID,
        request_fingerprint: str,
        actual_cost_usd: Decimal,
    ) -> None: ...

    def close(self) -> None: ...


class NoopBudgetLedger:
    """Explicit test boundary for callers that do not persist private runs."""

    def reserve(
        self,
        *,
        workspace_id: UUID,
        run_id: UUID,
        request_fingerprint: str,
        estimated_cost_usd: Decimal,
        run_limit_usd: Decimal,
        workspace_daily_limit_usd: Decimal,
        ticket_id: UUID | None = None,
    ) -> BudgetReservation:
        del run_limit_usd, workspace_daily_limit_usd, ticket_id
        return BudgetReservation(
            reservation_id=_reservation_id(workspace_id, request_fingerprint),
            workspace_id=workspace_id,
            run_id=run_id,
            request_fingerprint=request_fingerprint,
            reserved_cost_usd=_money(estimated_cost_usd),
        )

    def settle(self, *, reservation: BudgetReservation, actual_cost_usd: Decimal) -> BudgetTotals:
        del reservation
        cost = _money(actual_cost_usd)
        return BudgetTotals(run_cost_usd=cost, workspace_daily_cost_usd=cost)

    def release(self, *, reservation: BudgetReservation, spent_usd: Decimal = Decimal(0)) -> None:
        del reservation, spent_usd

    def reconcile_cached(
        self,
        *,
        workspace_id: UUID,
        run_id: UUID,
        request_fingerprint: str,
        actual_cost_usd: Decimal,
    ) -> None:
        del workspace_id, run_id, request_fingerprint, actual_cost_usd

    def close(self) -> None:
        pass


@dataclass(slots=True)
class _MemoryEntry:
    reservation: BudgetReservation
    status: str
    actual_cost_usd: Decimal | None = None


class InMemoryBudgetLedger:
    """Deterministic ledger used by gateway conformance and quota tests."""

    def __init__(self) -> None:
        self._entries: dict[tuple[UUID, str], _MemoryEntry] = {}
        self._lock = Lock()

    def reserve(
        self,
        *,
        workspace_id: UUID,
        run_id: UUID,
        request_fingerprint: str,
        estimated_cost_usd: Decimal,
        run_limit_usd: Decimal,
        workspace_daily_limit_usd: Decimal,
        ticket_id: UUID | None = None,
    ) -> BudgetReservation:
        del ticket_id
        estimate = _money(estimated_cost_usd)
        with self._lock:
            key = (workspace_id, request_fingerprint)
            existing = self._entries.get(key)
            if existing is not None and existing.status == "reserved":
                raise BudgetReservationRejected(
                    BudgetRejectionCode.RESERVATION_IN_PROGRESS,
                    limit_usd=run_limit_usd,
                    used_or_reserved_usd=self._run_total(run_id),
                )
            if existing is not None and existing.status == "settled":
                raise BudgetReservationRejected(
                    BudgetRejectionCode.ACCOUNTING_MISMATCH,
                    limit_usd=run_limit_usd,
                    used_or_reserved_usd=self._run_total(run_id),
                )
            run_total = self._run_total(run_id)
            if run_total + estimate > _money(run_limit_usd):
                raise BudgetReservationRejected(
                    BudgetRejectionCode.RUN_BUDGET_EXHAUSTED,
                    limit_usd=run_limit_usd,
                    used_or_reserved_usd=run_total,
                )
            workspace_total = self._workspace_total(workspace_id)
            if workspace_total + estimate > _money(workspace_daily_limit_usd):
                raise BudgetReservationRejected(
                    BudgetRejectionCode.WORKSPACE_DAILY_QUOTA_EXHAUSTED,
                    limit_usd=workspace_daily_limit_usd,
                    used_or_reserved_usd=workspace_total,
                )
            reservation = BudgetReservation(
                reservation_id=_reservation_id(workspace_id, request_fingerprint),
                workspace_id=workspace_id,
                run_id=run_id,
                request_fingerprint=request_fingerprint,
                reserved_cost_usd=estimate,
            )
            self._entries[key] = _MemoryEntry(reservation=reservation, status="reserved")
            return reservation

    def settle(self, *, reservation: BudgetReservation, actual_cost_usd: Decimal) -> BudgetTotals:
        actual = _money(actual_cost_usd)
        if actual > reservation.reserved_cost_usd:
            raise ValueError("actual cost exceeds the pre-dispatch reservation")
        with self._lock:
            entry = self._entries[(reservation.workspace_id, reservation.request_fingerprint)]
            entry.status = "settled"
            entry.actual_cost_usd = actual
            return BudgetTotals(
                run_cost_usd=self._run_spent(reservation.run_id),
                workspace_daily_cost_usd=self._workspace_total(reservation.workspace_id),
            )

    def release(self, *, reservation: BudgetReservation, spent_usd: Decimal = Decimal(0)) -> None:
        spent = _money(spent_usd)
        with self._lock:
            key = (reservation.workspace_id, reservation.request_fingerprint)
            entry = self._entries.get(key)
            if entry is None or entry.status != "reserved":
                return
            if spent == 0:
                entry.status = "released"
                return
            failure = _failed_reservation(reservation)
            del self._entries[key]
            self._entries[(failure.workspace_id, failure.request_fingerprint)] = _MemoryEntry(
                reservation=failure, status="settled", actual_cost_usd=spent
            )

    def reconcile_cached(
        self,
        *,
        workspace_id: UUID,
        run_id: UUID,
        request_fingerprint: str,
        actual_cost_usd: Decimal,
    ) -> None:
        del run_id
        with self._lock:
            entry = self._entries.get((workspace_id, request_fingerprint))
            if entry is not None and entry.status == "reserved":
                entry.status = "settled"
                entry.actual_cost_usd = _money(actual_cost_usd)

    def _run_total(self, run_id: UUID) -> Decimal:
        return _money(
            sum(
                (
                    entry.actual_cost_usd
                    if entry.status == "settled" and entry.actual_cost_usd is not None
                    else entry.reservation.reserved_cost_usd
                )
                for entry in self._entries.values()
                if entry.reservation.run_id == run_id and entry.status != "released"
            )
        )

    def _run_spent(self, run_id: UUID) -> Decimal:
        return _money(
            sum(
                entry.actual_cost_usd
                for entry in self._entries.values()
                if entry.reservation.run_id == run_id and entry.actual_cost_usd is not None
            )
        )

    def _workspace_total(self, workspace_id: UUID) -> Decimal:
        return _money(
            sum(
                (
                    entry.actual_cost_usd
                    if entry.status == "settled" and entry.actual_cost_usd is not None
                    else entry.reservation.reserved_cost_usd
                )
                for entry in self._entries.values()
                if entry.reservation.workspace_id == workspace_id and entry.status != "released"
            )
        )

    def close(self) -> None:
        pass


class PostgresBudgetLedger:
    """Serialise reservations by workspace, and by day for the whole site, so parallel workers
    cannot overspend."""

    def __init__(
        self,
        database_url: str,
        *,
        site_daily_limit_usd: Decimal = DEFAULT_SITE_DAILY_LIMIT_USD,
        telemetry: Telemetry | None = None,
        telemetry_hash_salt: str = "resolvelab-local-telemetry-salt",
    ) -> None:
        self._database_url = database_url
        self._site_daily_limit_usd = Decimal(site_daily_limit_usd)
        self._telemetry = telemetry or inert_telemetry("resolvelab-api")
        self._telemetry_hash_salt = telemetry_hash_salt

    def reserve(
        self,
        *,
        workspace_id: UUID,
        run_id: UUID,
        request_fingerprint: str,
        estimated_cost_usd: Decimal,
        run_limit_usd: Decimal,
        workspace_daily_limit_usd: Decimal,
        ticket_id: UUID | None = None,
    ) -> BudgetReservation:
        with self._telemetry.measured_span(
            "db.budget.reserve",
            {
                "resolvelab.run.id": str(run_id),
                "resolvelab.workspace.hash": workspace_hash(
                    str(workspace_id), self._telemetry_hash_salt
                ),
                "db.operation.name": "budget_reserve",
            },
            kind="database",
        ):
            return self._reserve(
                workspace_id=workspace_id,
                run_id=run_id,
                request_fingerprint=request_fingerprint,
                estimated_cost_usd=estimated_cost_usd,
                run_limit_usd=run_limit_usd,
                workspace_daily_limit_usd=workspace_daily_limit_usd,
                ticket_id=ticket_id,
            )

    def _reserve(
        self,
        *,
        workspace_id: UUID,
        run_id: UUID,
        request_fingerprint: str,
        estimated_cost_usd: Decimal,
        run_limit_usd: Decimal,
        workspace_daily_limit_usd: Decimal,
        ticket_id: UUID | None = None,
    ) -> BudgetReservation:
        estimate = _money(estimated_cost_usd)
        with connect(self._database_url, row_factory=dict_row) as connection:
            self._set_workspace_context(connection, workspace_id)
            self._lock_workspace(connection, workspace_id)
            connection.execute(
                """
                INSERT INTO application.workspace_quota_policies (
                  workspace_id, daily_cost_limit_usd
                )
                VALUES (%s, %s)
                ON CONFLICT (workspace_id) DO NOTHING
                """,
                (workspace_id, _money(workspace_daily_limit_usd)),
            )
            existing = connection.execute(
                """
                SELECT id, status
                FROM application.budget_reservations
                WHERE workspace_id = %s AND request_fingerprint = %s
                """,
                (workspace_id, request_fingerprint),
            ).fetchone()
            run_total = self._run_total(connection, workspace_id, run_id)
            policy = connection.execute(
                """
                SELECT daily_cost_limit_usd
                FROM application.workspace_quota_policies
                WHERE workspace_id = %s
                """,
                (workspace_id,),
            ).fetchone()
            if policy is None:
                raise RuntimeError("workspace quota policy was not created")
            policy_limit = min(
                _money(policy["daily_cost_limit_usd"]), _money(workspace_daily_limit_usd)
            )
            workspace_total = self._workspace_daily_total(connection, workspace_id)
            if existing is not None and existing["status"] == "reserved":
                raise BudgetReservationRejected(
                    BudgetRejectionCode.RESERVATION_IN_PROGRESS,
                    limit_usd=run_limit_usd,
                    used_or_reserved_usd=run_total,
                )
            if existing is not None and existing["status"] == "settled":
                raise BudgetReservationRejected(
                    BudgetRejectionCode.ACCOUNTING_MISMATCH,
                    limit_usd=run_limit_usd,
                    used_or_reserved_usd=run_total,
                )
            effective_run_limit = self._effective_run_limit(
                connection, workspace_id, run_id, run_limit_usd
            )
            if run_total + estimate > effective_run_limit:
                raise BudgetReservationRejected(
                    BudgetRejectionCode.RUN_BUDGET_EXHAUSTED,
                    limit_usd=effective_run_limit,
                    used_or_reserved_usd=run_total,
                )
            if workspace_total + estimate > policy_limit:
                raise BudgetReservationRejected(
                    BudgetRejectionCode.WORKSPACE_DAILY_QUOTA_EXHAUSTED,
                    limit_usd=policy_limit,
                    used_or_reserved_usd=workspace_total,
                )
            reservation = BudgetReservation(
                reservation_id=_reservation_id(workspace_id, request_fingerprint),
                workspace_id=workspace_id,
                run_id=run_id,
                request_fingerprint=request_fingerprint,
                reserved_cost_usd=estimate,
            )
            connection.execute(
                """
                INSERT INTO application.budget_reservations (
                  id, workspace_id, run_id, request_fingerprint, ticket_id,
                  reserved_cost_usd, actual_cost_usd, status, settled_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NULL, 'reserved', NULL)
                ON CONFLICT (workspace_id, request_fingerprint) DO UPDATE
                SET run_id = EXCLUDED.run_id,
                    ticket_id = EXCLUDED.ticket_id,
                    reserved_cost_usd = EXCLUDED.reserved_cost_usd,
                    actual_cost_usd = NULL,
                    status = 'reserved',
                    created_at = now(),
                    settled_at = NULL
                WHERE application.budget_reservations.status = 'released'
                """,
                (
                    reservation.reservation_id,
                    workspace_id,
                    run_id,
                    request_fingerprint,
                    ticket_id,
                    estimate,
                ),
            )
            self._commit_site_day(connection, estimate)
        return reservation

    def settle(self, *, reservation: BudgetReservation, actual_cost_usd: Decimal) -> BudgetTotals:
        actual = _money(actual_cost_usd)
        if actual > reservation.reserved_cost_usd:
            raise ValueError("actual cost exceeds the pre-dispatch reservation")
        with connect(self._database_url, row_factory=dict_row) as connection:
            self._set_workspace_context(connection, reservation.workspace_id)
            self._lock_workspace(connection, reservation.workspace_id)
            closed = connection.execute(
                """
                UPDATE application.budget_reservations
                SET status = 'settled', actual_cost_usd = %s, settled_at = now()
                WHERE id = %s AND workspace_id = %s AND status = 'reserved'
                RETURNING reserved_cost_usd, (created_at AT TIME ZONE 'UTC')::date AS day
                """,
                (actual, reservation.reservation_id, reservation.workspace_id),
            ).fetchone()
            self._correct_site_day(connection, closed, actual)
            totals = self._totals(connection, reservation.workspace_id, reservation.run_id)
            connection.execute(
                """
                UPDATE application.evaluation_runs
                SET cost_used_usd = %s
                WHERE workspace_id = %s AND id = %s
                """,
                (totals.run_cost_usd, reservation.workspace_id, reservation.run_id),
            )
        return totals

    def release(self, *, reservation: BudgetReservation, spent_usd: Decimal = Decimal(0)) -> None:
        spent = _money(spent_usd)
        with connect(self._database_url, row_factory=dict_row) as connection:
            self._set_workspace_context(connection, reservation.workspace_id)
            if spent == 0:
                closed = connection.execute(
                    """
                    UPDATE application.budget_reservations
                    SET status = 'released', settled_at = now()
                    WHERE id = %s AND workspace_id = %s AND status = 'reserved'
                    RETURNING reserved_cost_usd, (created_at AT TIME ZONE 'UTC')::date AS day
                    """,
                    (reservation.reservation_id, reservation.workspace_id),
                ).fetchone()
                self._correct_site_day(connection, closed, spent)
                return
            self._lock_workspace(connection, reservation.workspace_id)
            failure = _failed_reservation(reservation)
            closed = connection.execute(
                """
                UPDATE application.budget_reservations
                SET id = %s, request_fingerprint = %s, status = 'settled',
                    actual_cost_usd = %s, settled_at = now()
                WHERE id = %s AND workspace_id = %s AND status = 'reserved'
                RETURNING reserved_cost_usd, (created_at AT TIME ZONE 'UTC')::date AS day
                """,
                (
                    failure.reservation_id,
                    failure.request_fingerprint,
                    spent,
                    reservation.reservation_id,
                    reservation.workspace_id,
                ),
            ).fetchone()
            self._correct_site_day(connection, closed, spent)
            totals = self._totals(connection, reservation.workspace_id, reservation.run_id)
            connection.execute(
                """
                UPDATE application.evaluation_runs
                SET cost_used_usd = %s
                WHERE workspace_id = %s AND id = %s
                """,
                (totals.run_cost_usd, reservation.workspace_id, reservation.run_id),
            )

    def reconcile_cached(
        self,
        *,
        workspace_id: UUID,
        run_id: UUID,
        request_fingerprint: str,
        actual_cost_usd: Decimal,
    ) -> None:
        with connect(self._database_url, row_factory=dict_row) as connection:
            self._set_workspace_context(connection, workspace_id)
            self._lock_workspace(connection, workspace_id)
            closed = connection.execute(
                """
                UPDATE application.budget_reservations
                SET status = 'settled', actual_cost_usd = %s, settled_at = now()
                WHERE workspace_id = %s AND request_fingerprint = %s AND status = 'reserved'
                RETURNING reserved_cost_usd, (created_at AT TIME ZONE 'UTC')::date AS day
                """,
                (_money(actual_cost_usd), workspace_id, request_fingerprint),
            ).fetchone()
            self._correct_site_day(connection, closed, _money(actual_cost_usd))
            totals = self._totals(connection, workspace_id, run_id)
            connection.execute(
                """
                UPDATE application.evaluation_runs
                SET cost_used_usd = %s
                WHERE workspace_id = %s AND id = %s
                """,
                (totals.run_cost_usd, workspace_id, run_id),
            )

    def _commit_site_day(self, connection: Any, estimate: Decimal) -> None:
        """Add to today's total for every workspace together, or refuse and roll back."""
        if estimate == 0:
            return
        # The row lock taken here lasts until commit, so parallel calls are added one at a time.
        row = connection.execute(
            """
            INSERT INTO application.model_spend_days AS site (day, committed_usd)
            VALUES ((now() AT TIME ZONE 'UTC')::date, %s)
            ON CONFLICT (day) DO UPDATE
            SET committed_usd = site.committed_usd + EXCLUDED.committed_usd
            RETURNING committed_usd
            """,
            (estimate,),
        ).fetchone()
        if row["committed_usd"] > self._site_daily_limit_usd:
            raise BudgetReservationRejected(
                BudgetRejectionCode.SITE_DAILY_LIMIT_REACHED,
                limit_usd=self._site_daily_limit_usd,
                used_or_reserved_usd=row["committed_usd"] - estimate,
            )

    @staticmethod
    def _correct_site_day(connection: Any, closed: Any, spent: Decimal) -> None:
        """Replace a closed reservation's estimate with what it cost, on the day it was made."""
        if closed is None or closed["reserved_cost_usd"] == spent:
            return
        connection.execute(
            "UPDATE application.model_spend_days SET committed_usd = committed_usd + %s "
            "WHERE day = %s",
            (spent - closed["reserved_cost_usd"], closed["day"]),
        )

    @staticmethod
    def _set_workspace_context(connection: Any, workspace_id: UUID) -> None:
        connection.execute(
            "SELECT set_config('resolvelab.workspace_id', %s, true)", (str(workspace_id),)
        )

    @staticmethod
    def _lock_workspace(connection: Any, workspace_id: UUID) -> None:
        connection.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            (f"resolvelab-budget:{workspace_id}",),
        )

    @staticmethod
    def _effective_run_limit(
        connection: Any, workspace_id: UUID, run_id: UUID, requested_limit: Decimal
    ) -> Decimal:
        row = connection.execute(
            """
            SELECT budget_limit_usd
            FROM application.evaluation_runs
            WHERE workspace_id = %s AND id = %s
            """,
            (workspace_id, run_id),
        ).fetchone()
        if row is None:
            return _money(requested_limit)
        return min(_money(row["budget_limit_usd"]), _money(requested_limit))

    @staticmethod
    def _run_total(connection: Any, workspace_id: UUID, run_id: UUID) -> Decimal:
        row = connection.execute(
            """
            SELECT coalesce(sum(
              CASE WHEN status = 'settled' THEN actual_cost_usd ELSE reserved_cost_usd END
            ), 0) AS total
            FROM application.budget_reservations
            WHERE workspace_id = %s AND run_id = %s AND status IN ('reserved', 'settled')
            """,
            (workspace_id, run_id),
        ).fetchone()
        return _money(row["total"])

    @staticmethod
    def _run_spent(connection: Any, workspace_id: UUID, run_id: UUID) -> Decimal:
        """What the run has cost. Calls still open are left out: they aren't spent yet."""
        row = connection.execute(
            """
            SELECT coalesce(sum(actual_cost_usd), 0) AS total
            FROM application.budget_reservations
            WHERE workspace_id = %s AND run_id = %s AND status = 'settled'
            """,
            (workspace_id, run_id),
        ).fetchone()
        return _money(row["total"])

    @staticmethod
    def _workspace_daily_total(connection: Any, workspace_id: UUID) -> Decimal:
        row = connection.execute(
            """
            SELECT coalesce(sum(
              CASE WHEN status = 'settled' THEN actual_cost_usd ELSE reserved_cost_usd END
            ), 0) AS total
            FROM application.budget_reservations
            WHERE workspace_id = %s
              AND created_at >= date_trunc('day', now())
              AND status IN ('reserved', 'settled')
            """,
            (workspace_id,),
        ).fetchone()
        return _money(row["total"])

    def _totals(self, connection: Any, workspace_id: UUID, run_id: UUID) -> BudgetTotals:
        return BudgetTotals(
            run_cost_usd=self._run_spent(connection, workspace_id, run_id),
            workspace_daily_cost_usd=self._workspace_daily_total(connection, workspace_id),
        )

    def close(self) -> None:
        pass


def _money(value: Decimal | int) -> Decimal:
    return Decimal(value).quantize(MONEY_QUANTUM)


def _failed_reservation(reservation: BudgetReservation) -> BudgetReservation:
    """Move a paid failure to its own identity so the same request can be tried again."""
    failure_id = uuid4()
    fingerprint = hashlib.sha256(
        f"{reservation.request_fingerprint}:failed:{failure_id}".encode()
    ).hexdigest()
    return replace(reservation, reservation_id=failure_id, request_fingerprint=fingerprint)


def _reservation_id(workspace_id: UUID, request_fingerprint: str) -> UUID:
    return uuid5(
        NAMESPACE_URL,
        f"resolvelab:budget-reservation:{workspace_id}:{request_fingerprint}",
    )
