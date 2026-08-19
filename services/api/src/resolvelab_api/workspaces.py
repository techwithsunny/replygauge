"""Workspace-owned resource contracts and PostgreSQL repository."""

from threading import Lock
from typing import Annotated, Any, Literal, Protocol, cast
from uuid import UUID

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, ConfigDict, Field


class StrictWorkspaceModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class WorkspaceResponse(StrictWorkspaceModel):
    contract_version: Literal["1.0.0"] = "1.0.0"
    workspace_id: UUID
    name: str
    role: Literal["owner"] = "owner"
    dataset_count: Annotated[int, Field(ge=0)]
    run_count: Annotated[int, Field(ge=0)]


class DatasetResponse(StrictWorkspaceModel):
    contract_version: Literal["1.0.0"] = "1.0.0"
    dataset_id: UUID
    name: str
    source_type: Literal["synthetic", "upload"]


class RunResponse(StrictWorkspaceModel):
    contract_version: Literal["1.0.0"] = "1.0.0"
    run_id: UUID
    dataset_id: UUID
    status: Literal[
        "queued",
        "running",
        "succeeded",
        "completed_with_warnings",
        "failed",
        "cancelled",
    ]
    budget_limit_usd: Annotated[float, Field(ge=0, allow_inf_nan=False)] = 1
    cost_used_usd: Annotated[float, Field(ge=0, allow_inf_nan=False)] = 0
    budget_remaining_usd: Annotated[float, Field(ge=0, allow_inf_nan=False)] = 1
    budget_exhausted: bool = False
    warning_count: Annotated[int, Field(ge=0)] = 0
    failure_code: str | None = None


class WorkspaceRepository(Protocol):
    def ensure_for_owner(self, owner_user_id: str) -> WorkspaceResponse: ...

    def get_dataset(self, workspace_id: UUID, dataset_id: UUID) -> DatasetResponse | None: ...

    def get_run(self, workspace_id: UUID, run_id: UUID) -> RunResponse | None: ...

    def close(self) -> None: ...


class PostgresWorkspaceRepository:
    """Apply explicit workspace predicates with PostgreSQL RLS as defense in depth."""

    def __init__(self, database_url: str) -> None:
        self._pool = cast(
            ConnectionPool[Connection[dict[str, Any]]],
            ConnectionPool(
                conninfo=database_url,
                kwargs={"autocommit": False, "row_factory": dict_row},
                min_size=0,
                max_size=5,
                name="resolvelab-api-workspaces",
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

    def ensure_for_owner(self, owner_user_id: str) -> WorkspaceResponse:
        self._ensure_open()
        with self._pool.connection() as connection:
            row = connection.execute(
                """
                INSERT INTO application.workspaces (name, owner_user_id)
                VALUES ('ResolveLab workspace', %s)
                ON CONFLICT (owner_user_id) DO UPDATE SET owner_user_id = EXCLUDED.owner_user_id
                RETURNING id, name
                """,
                (owner_user_id,),
            ).fetchone()
            if row is None:
                raise RuntimeError("Workspace creation did not return a record")

            workspace_id = UUID(str(row["id"]))
            with connection.transaction():
                self._set_workspace_context(connection, workspace_id)
                counts = connection.execute(
                    """
                    SELECT
                      (
                        SELECT count(*)
                        FROM application.datasets
                        WHERE workspace_id = %s AND deleted_at IS NULL
                      )
                        AS dataset_count,
                      (
                        SELECT count(*)
                        FROM application.evaluation_runs
                        WHERE workspace_id = %s
                      ) AS run_count
                    """,
                    (workspace_id, workspace_id),
                ).fetchone()
            if counts is None:
                raise RuntimeError("Workspace counts did not return a record")

        return WorkspaceResponse(
            workspace_id=workspace_id,
            name=str(row["name"]),
            dataset_count=int(counts["dataset_count"]),
            run_count=int(counts["run_count"]),
        )

    def get_dataset(self, workspace_id: UUID, dataset_id: UUID) -> DatasetResponse | None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            row = connection.execute(
                """
                SELECT id, name, source_type
                FROM application.datasets
                WHERE workspace_id = %s AND id = %s AND deleted_at IS NULL
                """,
                (workspace_id, dataset_id),
            ).fetchone()
        if row is None:
            return None
        return DatasetResponse(
            dataset_id=UUID(str(row["id"])),
            name=str(row["name"]),
            source_type=cast(Literal["synthetic", "upload"], str(row["source_type"])),
        )

    def get_run(self, workspace_id: UUID, run_id: UUID) -> RunResponse | None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            row = connection.execute(
                """
                SELECT id, dataset_id, status, budget_limit_usd, cost_used_usd,
                       warning_count, failure_code
                FROM application.evaluation_runs
                WHERE workspace_id = %s AND id = %s
                """,
                (workspace_id, run_id),
            ).fetchone()
        if row is None:
            return None
        budget_limit = float(row["budget_limit_usd"])
        cost_used = float(row["cost_used_usd"])
        return RunResponse(
            run_id=UUID(str(row["id"])),
            dataset_id=UUID(str(row["dataset_id"])),
            status=cast(
                Literal[
                    "queued",
                    "running",
                    "succeeded",
                    "completed_with_warnings",
                    "failed",
                    "cancelled",
                ],
                str(row["status"]),
            ),
            budget_limit_usd=budget_limit,
            cost_used_usd=cost_used,
            budget_remaining_usd=max(0.0, round(budget_limit - cost_used, 6)),
            budget_exhausted=cost_used >= budget_limit,
            warning_count=int(row["warning_count"]),
            failure_code=None if row["failure_code"] is None else str(row["failure_code"]),
        )

    @staticmethod
    def _set_workspace_context(connection: Connection[dict[str, Any]], workspace_id: UUID) -> None:
        connection.execute(
            "SELECT set_config('resolvelab.workspace_id', %s, true)", (str(workspace_id),)
        )

    def close(self) -> None:
        if self._opened:
            self._pool.close()
