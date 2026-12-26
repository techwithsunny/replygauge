"""Independent durable retention sweeper with content-free evidence."""

import os
from dataclasses import dataclass
from datetime import UTC, datetime
from threading import Event
from typing import Any, Literal, Protocol
from uuid import NAMESPACE_URL, UUID, uuid5

import psycopg
from minio import Minio
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .telemetry import Telemetry


@dataclass(frozen=True, slots=True)
class RetentionObligation:
    kind: Literal["raw", "redacted"]
    workspace_id: UUID
    dataset_id: UUID
    object_key: str | None
    due_at: datetime
    raw_deleted: bool = False


@dataclass(frozen=True, slots=True)
class RetentionAlert:
    code: Literal["raw_deletion_overdue"]
    dataset_id: UUID
    due_at: datetime


@dataclass(frozen=True, slots=True)
class SweepReport:
    completed: int
    failed: int
    alerts: tuple[RetentionAlert, ...]


@dataclass(frozen=True, slots=True)
class OperationalSnapshot:
    """Content-free aggregate state used by operations dashboards and alerts."""

    overdue_raw_objects: int
    deletion_failures: int
    pending_dead_letters: int
    active_runs: int
    cost_mismatches: int


class RetentionRepository(Protocol):
    def due(self, *, now: datetime, limit: int) -> tuple[RetentionObligation, ...]: ...

    def complete_raw(self, obligation: RetentionObligation, *, overdue: bool) -> None: ...

    def expire_redacted(self, obligation: RetentionObligation) -> None: ...

    def record_failure(self, obligation: RetentionObligation, *, failure_code: str) -> None: ...


class RetentionObjectStore(Protocol):
    def delete(self, object_key: str) -> None: ...


class RetentionSweeper:
    def __init__(self, repository: RetentionRepository, object_store: RetentionObjectStore) -> None:
        self._repository = repository
        self._object_store = object_store

    def sweep(self, *, now: datetime, limit: int = 100) -> SweepReport:
        completed = 0
        failed = 0
        alerts: list[RetentionAlert] = []
        for obligation in self._repository.due(now=now, limit=limit):
            overdue = obligation.kind == "raw" and obligation.due_at < now
            if overdue:
                alerts.append(
                    RetentionAlert(
                        code="raw_deletion_overdue",
                        dataset_id=obligation.dataset_id,
                        due_at=obligation.due_at,
                    )
                )
            try:
                if obligation.object_key:
                    try:
                        self._object_store.delete(obligation.object_key)
                    except Exception:
                        # A file already deleted once can't hold up the rest.
                        if not obligation.raw_deleted:
                            raise
                if obligation.kind == "raw":
                    self._repository.complete_raw(obligation, overdue=overdue)
                else:
                    self._repository.expire_redacted(obligation)
                completed += 1
            except Exception:
                self._repository.record_failure(
                    obligation,
                    failure_code=(
                        "raw_object_delete_failed"
                        if obligation.kind == "raw"
                        else "redacted_retention_delete_failed"
                    ),
                )
                failed += 1
        return SweepReport(completed=completed, failed=failed, alerts=tuple(alerts))


class MinioRetentionObjectStore:
    def __init__(self) -> None:
        secure = os.getenv("RESOLVELAB_S3_SECURE", "false").lower() in {"1", "true", "yes"}
        self._bucket = os.getenv("RESOLVELAB_S3_BUCKET", "resolvelab-local")
        self._client = Minio(
            f"{os.getenv('RESOLVELAB_S3_HOST', 'object-store')}:"
            f"{os.getenv('RESOLVELAB_S3_PORT', '9000')}",
            access_key=os.getenv("RESOLVELAB_S3_ACCESS_KEY", "resolvelab-local"),
            secret_key=os.getenv("RESOLVELAB_S3_SECRET_KEY", "resolvelab-local-only"),
            secure=secure,
            region=os.getenv("RESOLVELAB_S3_REGION") or None,
        )

    def delete(self, object_key: str) -> None:
        self._client.remove_object(self._bucket, object_key)


class PostgresRetentionRepository:
    def __init__(self) -> None:
        self._database_url = os.getenv(
            "RESOLVELAB_DATABASE_URL",
            "postgresql://resolvelab:resolvelab-local-only@postgres:5432/resolvelab",
        )

    def due(self, *, now: datetime, limit: int) -> tuple[RetentionObligation, ...]:
        with psycopg.connect(self._database_url, row_factory=dict_row) as connection:
            rows = connection.execute(
                """
                SELECT
                  workspace_id,
                  id,
                  raw_object_key,
                  raw_delete_due_at,
                  retention_delete_due_at,
                  raw_deleted_at,
                  CASE
                    WHEN raw_deleted_at IS NULL AND raw_delete_due_at <= %s THEN 'raw'
                    ELSE 'redacted'
                  END AS obligation_kind
                FROM application.datasets
                WHERE deleted_at IS NULL
                  AND (
                    (raw_deleted_at IS NULL AND raw_delete_due_at <= %s)
                    OR (
                      retention_delete_due_at IS NOT NULL
                      AND retention_delete_due_at <= %s
                    )
                  )
                ORDER BY LEAST(
                  COALESCE(raw_delete_due_at, 'infinity'::timestamptz),
                  COALESCE(retention_delete_due_at, 'infinity'::timestamptz)
                )
                LIMIT %s
                """,
                (now, now, now, limit),
            ).fetchall()
        return tuple(_obligation_from_row(row) for row in rows)

    def complete_raw(self, obligation: RetentionObligation, *, overdue: bool) -> None:
        with psycopg.connect(self._database_url, row_factory=dict_row) as connection:
            _set_workspace_context(connection, obligation.workspace_id)
            connection.execute(
                """
                UPDATE application.datasets
                SET raw_deleted_at = COALESCE(raw_deleted_at, now()),
                    raw_overdue_alerted_at = CASE
                      WHEN %s THEN now() ELSE raw_overdue_alerted_at
                    END,
                    deletion_last_error_code = NULL
                WHERE workspace_id = %s AND id = %s AND deleted_at IS NULL
                """,
                (overdue, obligation.workspace_id, obligation.dataset_id),
            )
            _insert_event(
                connection,
                obligation,
                event_type="raw.deleted_overdue" if overdue else "raw.deleted",
                evidence={"status": "complete", "deadline_met": not overdue},
            )

    def expire_redacted(self, obligation: RetentionObligation) -> None:
        with psycopg.connect(self._database_url, row_factory=dict_row) as connection:
            _set_workspace_context(connection, obligation.workspace_id)
            # Locked first, so a scan or analysis still being saved ends, then is deleted too.
            connection.execute(
                "SELECT 1 FROM application.datasets WHERE workspace_id = %s AND id = %s FOR UPDATE",
                (obligation.workspace_id, obligation.dataset_id),
            )
            connection.execute(
                "DELETE FROM application.category_analyses "
                "WHERE workspace_id = %s AND dataset_id = %s",
                (obligation.workspace_id, obligation.dataset_id),
            )
            connection.execute(
                "DELETE FROM application.embedding_cache "
                "WHERE workspace_id = %s AND dataset_id = %s",
                (obligation.workspace_id, obligation.dataset_id),
            )
            connection.execute(
                "DELETE FROM application.tickets WHERE workspace_id = %s AND dataset_id = %s",
                (obligation.workspace_id, obligation.dataset_id),
            )
            connection.execute(
                """
                UPDATE application.datasets
                SET name = 'Expired dataset',
                    deleted_at = now(),
                    deletion_completed_at = now(),
                    raw_deleted_at = COALESCE(raw_deleted_at, now()),
                    privacy_status = 'deleted',
                    validation_status = 'pending',
                    content_hash = NULL,
                    mapping_json = '{}'::jsonb,
                    validation_report_json = NULL,
                    privacy_report_json = NULL,
                    ai_consent_version = NULL,
                    ai_consent_at = NULL,
                    ai_consent_by = NULL,
                    deletion_last_error_code = NULL
                WHERE workspace_id = %s AND id = %s AND deleted_at IS NULL
                """,
                (obligation.workspace_id, obligation.dataset_id),
            )
            _insert_event(
                connection,
                obligation,
                event_type="retention.expired",
                evidence={"status": "complete", "scope": "redacted_primary_storage"},
            )

    def purge_audit_events(self) -> None:
        """The published limit for audit records, consent included."""
        with psycopg.connect(self._database_url) as connection:
            connection.execute(
                "DELETE FROM application.audit_events "
                "WHERE created_at < now() - interval '365 days'"
            )

    def record_failure(self, obligation: RetentionObligation, *, failure_code: str) -> None:
        with psycopg.connect(self._database_url, row_factory=dict_row) as connection:
            _set_workspace_context(connection, obligation.workspace_id)
            connection.execute(
                """
                UPDATE application.datasets
                SET deletion_attempts = deletion_attempts + 1,
                    deletion_last_error_code = %s,
                    raw_overdue_alerted_at = CASE
                      WHEN %s = 'raw' THEN COALESCE(raw_overdue_alerted_at, now())
                      ELSE raw_overdue_alerted_at
                    END
                WHERE workspace_id = %s AND id = %s AND deleted_at IS NULL
                """,
                (
                    failure_code,
                    obligation.kind,
                    obligation.workspace_id,
                    obligation.dataset_id,
                ),
            )

    def operational_snapshot(self, *, now: datetime) -> OperationalSnapshot:
        with psycopg.connect(self._database_url, row_factory=dict_row) as connection:
            row = connection.execute(
                """
                WITH settled_costs AS (
                  SELECT workspace_id, run_id, COALESCE(SUM(actual_cost_usd), 0) AS cost_usd
                  FROM application.budget_reservations
                  WHERE status = 'settled'
                  GROUP BY workspace_id, run_id
                )
                SELECT
                  (
                    SELECT COUNT(*)
                    FROM application.datasets
                    WHERE deleted_at IS NULL
                      AND raw_deleted_at IS NULL
                      AND raw_delete_due_at < %(now)s
                  ) AS overdue_raw_objects,
                  (
                    SELECT COUNT(*)
                    FROM application.datasets
                    WHERE deleted_at IS NULL AND deletion_last_error_code IS NOT NULL
                  ) AS deletion_failures,
                  (
                    SELECT COUNT(*)
                    FROM application.dead_letter_items
                    WHERE status IN ('open', 'retrying')
                  ) AS pending_dead_letters,
                  (
                    SELECT COUNT(*)
                    FROM application.evaluation_runs
                    WHERE status IN ('queued', 'running')
                  ) AS active_runs,
                  (
                    SELECT COUNT(*)
                    FROM application.evaluation_runs AS run
                    LEFT JOIN settled_costs AS settled
                      ON settled.workspace_id = run.workspace_id AND settled.run_id = run.id
                    WHERE ABS(run.cost_used_usd - COALESCE(settled.cost_usd, 0)) > 0.000001
                  ) AS cost_mismatches
                """,
                {"now": now},
            ).fetchone()
        if row is None:
            raise RuntimeError("Operational snapshot query returned no result")
        return OperationalSnapshot(
            overdue_raw_objects=int(row["overdue_raw_objects"]),
            deletion_failures=int(row["deletion_failures"]),
            pending_dead_letters=int(row["pending_dead_letters"]),
            active_runs=int(row["active_runs"]),
            cost_mismatches=int(row["cost_mismatches"]),
        )


def run_retention_loop(stop: Event, telemetry: Telemetry | None = None) -> None:
    interval_seconds = max(5, int(os.getenv("RESOLVELAB_RETENTION_SWEEP_SECONDS", "60")))
    repository = PostgresRetentionRepository()
    object_store = MinioRetentionObjectStore()
    sweeper = RetentionSweeper(repository, object_store)
    while not stop.is_set():
        try:
            sweeper.sweep(now=datetime.now(UTC))
            repository.purge_audit_events()
            if telemetry is not None:
                telemetry.record_operational_snapshot(
                    repository.operational_snapshot(now=datetime.now(UTC))
                )
        except Exception:
            stop.wait(min(interval_seconds, 5))
            continue
        stop.wait(interval_seconds)


def _obligation_from_row(row: dict[str, Any]) -> RetentionObligation:
    kind: Literal["raw", "redacted"] = "raw" if row["obligation_kind"] == "raw" else "redacted"
    due_at = row["raw_delete_due_at"] if kind == "raw" else row["retention_delete_due_at"]
    return RetentionObligation(
        kind=kind,
        workspace_id=UUID(str(row["workspace_id"])),
        dataset_id=UUID(str(row["id"])),
        object_key=(None if row["raw_object_key"] is None else str(row["raw_object_key"])),
        due_at=due_at,
        raw_deleted=row["raw_deleted_at"] is not None,
    )


def _set_workspace_context(connection: Any, workspace_id: UUID) -> None:
    connection.execute(
        "SELECT set_config('resolvelab.workspace_id', %s, true)", (str(workspace_id),)
    )


def _insert_event(
    connection: Any,
    obligation: RetentionObligation,
    *,
    event_type: str,
    evidence: dict[str, object],
) -> None:
    event_id = uuid5(NAMESPACE_URL, f"resolvelab:{obligation.dataset_id}:{event_type}")
    connection.execute(
        """
        INSERT INTO application.audit_events (
          id, workspace_id, dataset_id, actor_user_id, event_type, evidence_json
        )
        VALUES (%s, %s, %s, 'system:retention-sweeper', %s, %s)
        ON CONFLICT (id) DO NOTHING
        """,
        (
            event_id,
            obligation.workspace_id,
            obligation.dataset_id,
            event_type,
            Jsonb(evidence),
        ),
    )
