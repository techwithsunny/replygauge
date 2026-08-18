"""Transactional idempotency, usage, and redacted dead-letter records."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from decimal import Decimal
from threading import Lock
from typing import Any, Literal, Protocol, cast
from uuid import NAMESPACE_URL, UUID, uuid5

from psycopg import Connection, connect
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .temporal_workflow import EvaluationStageInput

RunState = Literal["succeeded", "failed", "completed_with_warnings"]
RunTerminalState = Literal["failed", "completed_with_warnings"]
SAFE_ERROR_CLASS = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,119}$")


@dataclass(frozen=True, slots=True)
class BillableUsage:
    request_fingerprint: str
    provider: str
    model: str
    configuration_id: str
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal
    latency_ms: int

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-f0-9]{64}", self.request_fingerprint):
            raise ValueError("request_fingerprint must be a lowercase SHA-256 digest")
        if not self.provider or not self.model or not self.configuration_id:
            raise ValueError("provider usage identifiers must not be empty")
        if min(self.input_tokens, self.output_tokens, self.latency_ms) < 0:
            raise ValueError("usage counters must not be negative")
        if self.cost_usd < 0:
            raise ValueError("usage cost must not be negative")


@dataclass(frozen=True, slots=True)
class ActivityClaim:
    execution_id: UUID
    result_id: str | None


@dataclass(frozen=True, slots=True)
class DeadLetterRecord:
    dead_letter_id: UUID
    run_id: UUID
    activity_name: str
    error_class: str
    attempts: int
    redacted_context: dict[str, str]
    run_state: RunTerminalState


class ActivityAlreadyRunning(RuntimeError):
    """A still-leased duplicate should be retried without repeating its side effect."""


class ActivityRecordRepository(Protocol):
    def claim(
        self,
        *,
        stage: EvaluationStageInput,
        input_hash: str,
        idempotency_key: str,
        attempt: int,
    ) -> ActivityClaim: ...

    def complete(
        self,
        *,
        stage: EvaluationStageInput,
        claim: ActivityClaim,
        result_id: str,
        usage: BillableUsage | None,
    ) -> None: ...

    def fail(
        self,
        *,
        stage: EvaluationStageInput,
        claim: ActivityClaim,
        input_hash: str,
        idempotency_key: str,
        error_class: str,
        attempt: int,
        exhausted: bool,
        required: bool,
    ) -> DeadLetterRecord | None: ...

    def close(self) -> None: ...


def input_hash_for(stage: EvaluationStageInput) -> str:
    canonical = json.dumps(asdict(stage), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def idempotency_key_for(stage: EvaluationStageInput, input_hash: str | None = None) -> str:
    resolved_input_hash = input_hash or input_hash_for(stage)
    canonical = "\x1f".join(
        (stage.run_id, stage.stage_name, resolved_input_hash, stage.implementation_version)
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def safe_error_class(error: Exception) -> str:
    candidate = type(error).__name__
    return candidate if SAFE_ERROR_CLASS.fullmatch(candidate) else "UnhandledActivityError"


def redacted_failure_context(
    stage: EvaluationStageInput, *, input_hash: str, idempotency_key: str
) -> dict[str, str]:
    return {
        "activity_name": stage.stage_name,
        "configuration_id": stage.configuration_id,
        "dataset_id": stage.dataset_id,
        "idempotency_key": idempotency_key,
        "implementation_version": stage.implementation_version,
        "input_hash": input_hash,
        "run_id": stage.run_id,
    }


class PostgresActivityRecordRepository:
    """Use row locks and unique constraints to own every mutating activity once."""

    def __init__(self, database_url: str) -> None:
        self._database_url = database_url

    def claim(
        self,
        *,
        stage: EvaluationStageInput,
        input_hash: str,
        idempotency_key: str,
        attempt: int,
    ) -> ActivityClaim:
        workspace_id = UUID(stage.workspace_id)
        execution_id = uuid5(NAMESPACE_URL, f"resolvelab:activity:{idempotency_key}")
        with connect(self._database_url, row_factory=dict_row) as connection:
            self._set_workspace_context(connection, workspace_id)
            connection.execute(
                """
                INSERT INTO application.activity_executions (
                  id, workspace_id, run_id, activity_name, input_hash,
                  implementation_version, idempotency_key, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'pending')
                ON CONFLICT (workspace_id, idempotency_key) DO NOTHING
                """,
                (
                    execution_id,
                    workspace_id,
                    UUID(stage.run_id),
                    stage.stage_name,
                    input_hash,
                    stage.implementation_version,
                    idempotency_key,
                ),
            )
            row = connection.execute(
                """
                SELECT id, status, result_id, lease_expires_at > now() AS lease_active
                FROM application.activity_executions
                WHERE workspace_id = %s AND idempotency_key = %s
                FOR UPDATE
                """,
                (workspace_id, idempotency_key),
            ).fetchone()
            if row is None:
                raise RuntimeError("activity claim did not return a record")
            if row["status"] == "succeeded":
                return ActivityClaim(UUID(str(row["id"])), str(row["result_id"]))
            if row["status"] == "running" and bool(row["lease_active"]):
                raise ActivityAlreadyRunning("the logical activity already has an active lease")
            connection.execute(
                """
                UPDATE application.activity_executions
                SET status = 'running', result_id = NULL,
                    attempt_count = greatest(attempt_count, %s),
                    lease_expires_at = now() + interval '15 minutes',
                    last_error_class = NULL, updated_at = now(), completed_at = NULL
                WHERE id = %s
                """,
                (attempt, execution_id),
            )
        return ActivityClaim(execution_id, None)

    def complete(
        self,
        *,
        stage: EvaluationStageInput,
        claim: ActivityClaim,
        result_id: str,
        usage: BillableUsage | None,
    ) -> None:
        workspace_id = UUID(stage.workspace_id)
        with connect(self._database_url, row_factory=dict_row) as connection:
            self._set_workspace_context(connection, workspace_id)
            if usage is not None:
                usage_id = uuid5(NAMESPACE_URL, f"resolvelab:activity-usage:{claim.execution_id}")
                connection.execute(
                    """
                    INSERT INTO application.activity_usage_records (
                      id, workspace_id, run_id, activity_execution_id,
                      request_fingerprint, provider, model, configuration_id,
                      input_tokens, output_tokens, cost_usd, latency_ms
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (activity_execution_id) DO NOTHING
                    """,
                    (
                        usage_id,
                        workspace_id,
                        UUID(stage.run_id),
                        claim.execution_id,
                        usage.request_fingerprint,
                        usage.provider,
                        usage.model,
                        usage.configuration_id,
                        usage.input_tokens,
                        usage.output_tokens,
                        usage.cost_usd,
                        usage.latency_ms,
                    ),
                )
            connection.execute(
                """
                UPDATE application.activity_executions
                SET status = 'succeeded', result_id = %s, lease_expires_at = NULL,
                    updated_at = now(), completed_at = now()
                WHERE id = %s
                """,
                (result_id, claim.execution_id),
            )
            if stage.stage_name == "schedule_retention_cleanup":
                connection.execute(
                    """
                    UPDATE application.evaluation_runs
                    SET status = CASE
                      WHEN status = 'completed_with_warnings' THEN status
                      ELSE 'succeeded'
                    END
                    WHERE workspace_id = %s AND id = %s
                    """,
                    (workspace_id, UUID(stage.run_id)),
                )

    def fail(
        self,
        *,
        stage: EvaluationStageInput,
        claim: ActivityClaim,
        input_hash: str,
        idempotency_key: str,
        error_class: str,
        attempt: int,
        exhausted: bool,
        required: bool,
    ) -> DeadLetterRecord | None:
        workspace_id = UUID(stage.workspace_id)
        with connect(self._database_url, row_factory=dict_row) as connection:
            self._set_workspace_context(connection, workspace_id)
            connection.execute(
                """
                UPDATE application.activity_executions
                SET status = 'failed', result_id = NULL, lease_expires_at = NULL,
                    attempt_count = greatest(attempt_count, %s), last_error_class = %s,
                    updated_at = now(), completed_at = NULL
                WHERE id = %s
                """,
                (attempt, error_class, claim.execution_id),
            )
            if not exhausted:
                return None

            run_state: RunTerminalState = "failed" if required else "completed_with_warnings"
            context = redacted_failure_context(
                stage, input_hash=input_hash, idempotency_key=idempotency_key
            )
            dead_letter_id = uuid5(NAMESPACE_URL, f"resolvelab:dead-letter:{claim.execution_id}")
            connection.execute(
                """
                INSERT INTO application.dead_letter_items (
                  id, workspace_id, run_id, activity_execution_id, activity_name,
                  error_class, attempts, redacted_context_json, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'open')
                ON CONFLICT (activity_execution_id) DO NOTHING
                """,
                (
                    dead_letter_id,
                    workspace_id,
                    UUID(stage.run_id),
                    claim.execution_id,
                    stage.stage_name,
                    error_class,
                    attempt,
                    Jsonb(context),
                ),
            )
            connection.execute(
                """
                INSERT INTO application.dead_letter_events (
                  workspace_id, dead_letter_id, action
                )
                VALUES (%s, %s, 'created')
                ON CONFLICT DO NOTHING
                """,
                (workspace_id, dead_letter_id),
            )
            connection.execute(
                """
                UPDATE application.evaluation_runs
                SET status = %s
                WHERE workspace_id = %s AND id = %s
                """,
                (run_state, workspace_id, UUID(stage.run_id)),
            )
        return DeadLetterRecord(
            dead_letter_id=dead_letter_id,
            run_id=UUID(stage.run_id),
            activity_name=stage.stage_name,
            error_class=error_class,
            attempts=attempt,
            redacted_context=context,
            run_state=run_state,
        )

    @staticmethod
    def _set_workspace_context(connection: Connection[dict[str, Any]], workspace_id: UUID) -> None:
        connection.execute(
            "SELECT set_config('resolvelab.workspace_id', %s, true)", (str(workspace_id),)
        )

    def close(self) -> None:
        pass


class InMemoryActivityRecordRepository:
    """Thread-safe test repository with the same logical uniqueness constraints."""

    def __init__(self) -> None:
        self._lock = Lock()
        self.executions: dict[str, dict[str, Any]] = {}
        self.usage_records: dict[UUID, BillableUsage] = {}
        self.dead_letters: dict[UUID, DeadLetterRecord] = {}
        self.run_states: dict[UUID, RunState] = {}

    def claim(
        self,
        *,
        stage: EvaluationStageInput,
        input_hash: str,
        idempotency_key: str,
        attempt: int,
    ) -> ActivityClaim:
        del input_hash
        with self._lock:
            record = self.executions.get(idempotency_key)
            if record is not None and record["status"] == "succeeded":
                return ActivityClaim(cast(UUID, record["id"]), cast(str, record["result_id"]))
            if record is not None and record["status"] == "running":
                raise ActivityAlreadyRunning("the logical activity already has an active lease")
            execution_id = uuid5(NAMESPACE_URL, f"resolvelab:activity:{idempotency_key}")
            self.executions[idempotency_key] = {
                "id": execution_id,
                "status": "running",
                "attempt": attempt,
                "stage_name": stage.stage_name,
                "result_id": None,
            }
            return ActivityClaim(execution_id, None)

    def complete(
        self,
        *,
        stage: EvaluationStageInput,
        claim: ActivityClaim,
        result_id: str,
        usage: BillableUsage | None,
    ) -> None:
        with self._lock:
            record = next(
                item for item in self.executions.values() if item["id"] == claim.execution_id
            )
            record.update({"status": "succeeded", "result_id": result_id})
            if usage is not None:
                self.usage_records.setdefault(claim.execution_id, usage)
            if stage.stage_name == "schedule_retention_cleanup":
                current = self.run_states.get(UUID(stage.run_id))
                self.run_states[UUID(stage.run_id)] = (
                    current if current == "completed_with_warnings" else "succeeded"
                )

    def fail(
        self,
        *,
        stage: EvaluationStageInput,
        claim: ActivityClaim,
        input_hash: str,
        idempotency_key: str,
        error_class: str,
        attempt: int,
        exhausted: bool,
        required: bool,
    ) -> DeadLetterRecord | None:
        with self._lock:
            record = self.executions[idempotency_key]
            record.update({"status": "failed", "attempt": attempt, "error_class": error_class})
            if not exhausted:
                return None
            run_state: RunTerminalState = "failed" if required else "completed_with_warnings"
            dead_letter_id = uuid5(NAMESPACE_URL, f"resolvelab:dead-letter:{claim.execution_id}")
            dead_letter = DeadLetterRecord(
                dead_letter_id=dead_letter_id,
                run_id=UUID(stage.run_id),
                activity_name=stage.stage_name,
                error_class=error_class,
                attempts=attempt,
                redacted_context=redacted_failure_context(
                    stage, input_hash=input_hash, idempotency_key=idempotency_key
                ),
                run_state=run_state,
            )
            self.dead_letters.setdefault(claim.execution_id, dead_letter)
            self.run_states[UUID(stage.run_id)] = run_state
            return self.dead_letters[claim.execution_id]

    def close(self) -> None:
        pass
