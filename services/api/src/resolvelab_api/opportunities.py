"""Workspace-scoped opportunity scoring persistence and API contracts."""

from __future__ import annotations

from collections.abc import Sequence
from threading import Lock
from typing import Annotated, Any, Literal, Protocol, cast
from uuid import UUID

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, ConfigDict, Field
from resolvelab_worker.opportunities import (
    ComponentScore,
    OpportunityCategory,
    OpportunityScoring,
    OpportunityTicket,
)


class OpportunityScoringRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    analysis_id: UUID


class OpportunityComponentResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: str
    label: str
    score: Annotated[float, Field(ge=0, le=1)]
    weight: Annotated[float, Field(ge=-1, le=1)]
    status: Literal["heuristic", "directional", "unavailable"]
    formula: str
    sample_size: Annotated[int, Field(ge=0)]


class OpportunityScoreResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    opportunity_id: UUID
    category_id: UUID
    category_name: str
    rank: Annotated[int, Field(gt=0)]
    score: Annotated[float, Field(ge=0, le=1)]
    mandatory_review: bool
    risk_flags: tuple[str, ...]
    components: tuple[OpportunityComponentResponse, ...]
    explanation: str


class OpportunityScoringResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    contract_version: Literal["1.0.0"] = "1.0.0"
    scoring_id: UUID
    analysis_id: UUID
    dataset_id: UUID
    status: Literal["completed"] = "completed"
    scoring_version: str
    opportunities: tuple[OpportunityScoreResponse, ...]
    methodology_note: str = (
        "Scores use train tickets only. They are heuristics or directional estimates, not observed "
        "automation outcomes; mandatory-review policy overrides volume and value."
    )


class OpportunityRepository(Protocol):
    def load_inputs(
        self, *, workspace_id: UUID, dataset_id: UUID, analysis_id: UUID
    ) -> tuple[tuple[OpportunityCategory, ...], tuple[OpportunityTicket, ...]]: ...

    def get_scoring(
        self, *, workspace_id: UUID, scoring_id: UUID
    ) -> OpportunityScoringResponse | None: ...

    def save_scoring(
        self,
        *,
        workspace_id: UUID,
        dataset_id: UUID,
        scoring: OpportunityScoring,
        response: OpportunityScoringResponse,
    ) -> None: ...

    def close(self) -> None: ...


class PostgresOpportunityRepository:
    def __init__(self, database_url: str) -> None:
        self._pool = cast(
            ConnectionPool[Connection[dict[str, Any]]],
            ConnectionPool(
                conninfo=database_url,
                kwargs={"autocommit": False, "row_factory": dict_row},
                min_size=0,
                max_size=5,
                name="resolvelab-api-opportunities",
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

    def load_inputs(
        self, *, workspace_id: UUID, dataset_id: UUID, analysis_id: UUID
    ) -> tuple[tuple[OpportunityCategory, ...], tuple[OpportunityTicket, ...]]:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            category_rows = connection.execute(
                """
                SELECT id, category_key, name, disposition, train_count, stability_score,
                       historical_labels_json
                FROM application.categories
                WHERE workspace_id = %s AND dataset_id = %s AND analysis_id = %s
                ORDER BY category_key, id
                """,
                (workspace_id, dataset_id, analysis_id),
            ).fetchall()
            ticket_rows = connection.execute(
                """
                SELECT id, discovered_category_id, subject, body, agent_reply, resolution_text,
                       resolution_minutes, knowledge_refs_json
                FROM application.tickets
                WHERE workspace_id = %s AND dataset_id = %s AND split = 'train'
                  AND discovered_category_id IS NOT NULL
                ORDER BY id
                """,
                (workspace_id, dataset_id),
            ).fetchall()
        categories = tuple(
            OpportunityCategory(
                category_id=UUID(str(row["id"])),
                category_key=str(row["category_key"]),
                name=str(row["name"]),
                disposition=cast(Literal["stable", "human_review"], row["disposition"]),
                train_count=int(row["train_count"]),
                stability_score=float(row["stability_score"]),
                historical_labels=tuple(
                    str(item["label"]) for item in row["historical_labels_json"]
                ),
            )
            for row in category_rows
        )
        tickets = tuple(
            OpportunityTicket(
                ticket_id=UUID(str(row["id"])),
                category_id=UUID(str(row["discovered_category_id"])),
                subject="" if row["subject"] is None else str(row["subject"]),
                body=str(row["body"]),
                agent_reply=None if row["agent_reply"] is None else str(row["agent_reply"]),
                resolution_text=(
                    None if row["resolution_text"] is None else str(row["resolution_text"])
                ),
                resolution_minutes=(
                    None if row["resolution_minutes"] is None else float(row["resolution_minutes"])
                ),
                knowledge_refs=_string_tuple(row["knowledge_refs_json"]),
            )
            for row in ticket_rows
        )
        return categories, tickets

    def get_scoring(
        self, *, workspace_id: UUID, scoring_id: UUID
    ) -> OpportunityScoringResponse | None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            row = connection.execute(
                """
                SELECT result_json
                FROM application.opportunity_scoring_runs
                WHERE workspace_id = %s AND id = %s
                """,
                (workspace_id, scoring_id),
            ).fetchone()
        return (
            None if row is None else OpportunityScoringResponse.model_validate(row["result_json"])
        )

    def save_scoring(
        self,
        *,
        workspace_id: UUID,
        dataset_id: UUID,
        scoring: OpportunityScoring,
        response: OpportunityScoringResponse,
    ) -> None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            connection.execute(
                """
                INSERT INTO application.opportunity_scoring_runs (
                  id, workspace_id, dataset_id, analysis_id, scoring_version, result_json
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET result_json = EXCLUDED.result_json
                """,
                (
                    scoring.scoring_id,
                    workspace_id,
                    dataset_id,
                    scoring.analysis_id,
                    scoring.scoring_version,
                    Jsonb(response.model_dump(mode="json")),
                ),
            )
            with connection.cursor() as cursor:
                cursor.executemany(
                    """
                    INSERT INTO application.opportunity_scores (
                      id, workspace_id, dataset_id, scoring_id, category_id, rank, score,
                      mandatory_review, risk_flags, component_scores_json
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                      rank = EXCLUDED.rank,
                      score = EXCLUDED.score,
                      mandatory_review = EXCLUDED.mandatory_review,
                      risk_flags = EXCLUDED.risk_flags,
                      component_scores_json = EXCLUDED.component_scores_json
                    """,
                    (
                        (
                            opportunity.opportunity_id,
                            workspace_id,
                            dataset_id,
                            scoring.scoring_id,
                            opportunity.category_id,
                            opportunity.rank,
                            opportunity.score,
                            opportunity.mandatory_review,
                            list(opportunity.risk_flags),
                            Jsonb([_component_payload(item) for item in opportunity.components]),
                        )
                        for opportunity in scoring.opportunities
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


def scoring_response(dataset_id: UUID, scoring: OpportunityScoring) -> OpportunityScoringResponse:
    return OpportunityScoringResponse(
        scoring_id=scoring.scoring_id,
        analysis_id=scoring.analysis_id,
        dataset_id=dataset_id,
        scoring_version=scoring.scoring_version,
        opportunities=tuple(
            OpportunityScoreResponse(
                opportunity_id=item.opportunity_id,
                category_id=item.category_id,
                category_name=item.category_name,
                rank=item.rank,
                score=item.score,
                mandatory_review=item.mandatory_review,
                risk_flags=item.risk_flags,
                components=tuple(
                    OpportunityComponentResponse.model_validate(_component_payload(component))
                    for component in item.components
                ),
                explanation=item.explanation,
            )
            for item in scoring.opportunities
        ),
    )


def _component_payload(component: ComponentScore) -> dict[str, object]:
    return {
        "key": component.key,
        "label": component.label,
        "score": component.score,
        "weight": component.weight,
        "status": component.status,
        "formula": component.formula,
        "sample_size": component.sample_size,
    }


def _string_tuple(value: object) -> tuple[str, ...]:
    if not isinstance(value, Sequence) or isinstance(value, str | bytes):
        return ()
    return tuple(str(item) for item in value if isinstance(item, str) and item.strip())
