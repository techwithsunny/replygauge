"""Model gateway prompt and call persistence."""

from __future__ import annotations

import hashlib
import json
from threading import Lock
from typing import Any, Protocol, cast
from uuid import UUID

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, ConfigDict, Field

from .models import GatewayResult, ModelOperation


class PromptVersion(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    prompt_version_id: UUID
    operation: ModelOperation
    semantic_version: str
    template: str = Field(min_length=1, max_length=20_000)
    max_output_tokens: int = Field(ge=1, le=16_384)
    timeout_seconds: int = Field(ge=1, le=300)
    change_note: str = Field(min_length=1, max_length=1_000)

    @property
    def content_hash(self) -> str:
        payload = json.dumps(
            {
                "change_note": self.change_note,
                "max_output_tokens": self.max_output_tokens,
                "operation": self.operation.value,
                "semantic_version": self.semantic_version,
                "template": self.template,
                "timeout_seconds": self.timeout_seconds,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(payload.encode()).hexdigest()


class GatewayRepository(Protocol):
    def get_result(
        self,
        *,
        workspace_id: UUID,
        request_fingerprint: str,
        output_type: type[BaseModel],
    ) -> GatewayResult | None: ...

    def save_result(
        self,
        *,
        workspace_id: UUID,
        prompt: PromptVersion,
        result: GatewayResult,
        dataset_id: UUID | None = None,
    ) -> None: ...

    def close(self) -> None: ...


class PostgresGatewayRepository:
    def __init__(self, database_url: str) -> None:
        self._pool = cast(
            ConnectionPool[Connection[dict[str, Any]]],
            ConnectionPool(
                conninfo=database_url,
                kwargs={"autocommit": False, "row_factory": dict_row},
                min_size=0,
                max_size=5,
                name="resolvelab-api-model-gateway",
                open=False,
            ),
        )
        self._open_lock = Lock()
        self._opened = False

    def _ensure_open(self) -> None:
        if self._opened:
            return
        with self._open_lock:
            if not self._opened:
                self._pool.open()
                self._opened = True

    def get_result(
        self,
        *,
        workspace_id: UUID,
        request_fingerprint: str,
        output_type: type[BaseModel],
    ) -> GatewayResult | None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            row = connection.execute(
                """
                SELECT result_json
                FROM application.model_calls
                WHERE workspace_id = %s AND request_fingerprint = %s AND status = 'succeeded'
                  AND result_json IS NOT NULL
                """,
                (workspace_id, request_fingerprint),
            ).fetchone()
        if row is None:
            return None
        payload = dict(row["result_json"])
        payload["output"] = output_type.model_validate(payload["output"])
        return GatewayResult.model_validate(payload)

    def save_result(
        self,
        *,
        workspace_id: UUID,
        prompt: PromptVersion,
        result: GatewayResult,
        dataset_id: UUID | None = None,
    ) -> None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            # The lock makes a dataset deletion wait, or makes this wait for it. Either way, no
            # answer is kept for a dataset that is gone. The cost is.
            keep_answer = (
                dataset_id is None
                or connection.execute(
                    """
                    SELECT 1 FROM application.datasets
                    WHERE workspace_id = %s AND id = %s AND deleted_at IS NULL
                    FOR SHARE
                    """,
                    (workspace_id, dataset_id),
                ).fetchone()
                is not None
            )
            output_type = type(result.output)
            connection.execute(
                """
                INSERT INTO application.prompt_versions (
                  id, purpose, semantic_version, template, schema_json, content_hash, change_note
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO NOTHING
                """,
                (
                    prompt.prompt_version_id,
                    prompt.operation.value,
                    prompt.semantic_version,
                    prompt.template,
                    Jsonb(output_type.model_json_schema()),
                    result.prompt_content_hash,
                    prompt.change_note,
                ),
            )
            connection.execute(
                """
                INSERT INTO application.model_calls (
                  id, workspace_id, run_id, activity_id, operation, request_fingerprint,
                  provider, model, configuration_id, prompt_version_id, input_tokens,
                  output_tokens, cost_usd, latency_ms, attempts, repaired, status, result_json,
                  dataset_id
                )
                VALUES (
                  %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                  'succeeded', %s, %s
                )
                ON CONFLICT (workspace_id, request_fingerprint) DO NOTHING
                """,
                (
                    result.model_call_id,
                    workspace_id,
                    result.run_id,
                    result.activity_id,
                    result.operation.value,
                    result.request_fingerprint,
                    result.provider,
                    result.model,
                    result.configuration_id,
                    result.prompt_version_id,
                    result.usage.input_tokens,
                    result.usage.output_tokens,
                    result.usage.cost_usd,
                    result.usage.latency_ms,
                    result.attempts,
                    result.repaired,
                    Jsonb(result.model_dump(mode="json")) if keep_answer else None,
                    dataset_id,
                ),
            )

    @staticmethod
    def _set_workspace_context(connection: Connection[dict[str, Any]], workspace_id: UUID) -> None:
        connection.execute(
            "SELECT set_config('resolvelab.workspace_id', %s, true)", (str(workspace_id),)
        )

    def close(self) -> None:
        if self._opened:
            self._pool.close()


class InMemoryGatewayRepository:
    """Deterministic test/local repository with the same idempotency semantics."""

    def __init__(self) -> None:
        self.results: dict[tuple[UUID, str], GatewayResult] = {}
        self.save_count = 0

    def get_result(
        self,
        *,
        workspace_id: UUID,
        request_fingerprint: str,
        output_type: type[BaseModel],
    ) -> GatewayResult | None:
        del output_type
        return self.results.get((workspace_id, request_fingerprint))

    def save_result(
        self,
        *,
        workspace_id: UUID,
        prompt: PromptVersion,
        result: GatewayResult,
        dataset_id: UUID | None = None,
    ) -> None:
        del prompt, dataset_id
        self.results.setdefault((workspace_id, result.request_fingerprint), result)
        self.save_count += 1

    def close(self) -> None:
        pass
