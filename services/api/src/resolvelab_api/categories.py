"""Workspace-scoped category analysis persistence and API contracts."""

import json
from collections.abc import Mapping
from threading import Lock
from typing import Annotated, Any, Literal, Protocol, cast
from uuid import UUID

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, ConfigDict, Field
from resolvelab_worker.categories import CategoryAnalysis, RedactedTicket


class DatasetDeleted(RuntimeError):
    pass


class CategoryAnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    split_seed: Annotated[int, Field(ge=0, le=2_147_483_647)] = 20_260_817


class CategoryEvidenceResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    ticket_id: UUID
    redacted_text: str


class HistoricalLabelResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    label: str
    train_count: int


class DiscoveredCategoryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    category_id: UUID
    category_key: str
    name: str
    disposition: Literal["stable", "human_review"]
    ticket_count: int
    train_count: int
    validation_count: int
    test_count: int
    stability_score: float
    historical_labels: tuple[HistoricalLabelResponse, ...]
    representative_evidence: tuple[CategoryEvidenceResponse, ...]


class CategorySplitResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    train: int
    validation: int
    test: int


class CategoryAnalysisResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    contract_version: Literal["1.0.0"] = "1.0.0"
    analysis_id: UUID
    dataset_id: UUID
    status: Literal["completed"] = "completed"
    dataset_hash: str
    split_seed: int
    split: CategorySplitResponse
    pipeline_version: str
    embedding_version: str
    naming_version: str
    stability_score: float
    cache_hits: int
    cache_misses: int
    categories: tuple[DiscoveredCategoryResponse, ...]
    methodology_note: str = (
        "Discovered categories and names use train tickets only; validation and test tickets are "
        "assigned after the taxonomy is fixed."
    )


class CategoryRepository(Protocol):
    def load_tickets(
        self, *, workspace_id: UUID, dataset_id: UUID
    ) -> tuple[RedactedTicket, ...]: ...

    def load_embeddings(
        self, *, workspace_id: UUID, dataset_id: UUID, provider_version: str
    ) -> Mapping[str, tuple[float, ...]]: ...

    def get_analysis(
        self, *, workspace_id: UUID, analysis_id: UUID
    ) -> CategoryAnalysisResponse | None: ...

    def save_analysis(
        self,
        *,
        workspace_id: UUID,
        dataset_id: UUID,
        analysis: CategoryAnalysis,
        response: CategoryAnalysisResponse,
    ) -> None: ...

    def close(self) -> None: ...


class PostgresCategoryRepository:
    def __init__(self, database_url: str) -> None:
        self._pool = cast(
            ConnectionPool[Connection[dict[str, Any]]],
            ConnectionPool(
                conninfo=database_url,
                kwargs={"autocommit": False, "row_factory": dict_row},
                min_size=0,
                max_size=5,
                name="resolvelab-api-categories",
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

    def load_tickets(self, *, workspace_id: UUID, dataset_id: UUID) -> tuple[RedactedTicket, ...]:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            rows = connection.execute(
                """
                SELECT id, source_ticket_id, subject, body, historical_category
                FROM application.tickets
                WHERE workspace_id = %s AND dataset_id = %s
                ORDER BY id
                """,
                (workspace_id, dataset_id),
            ).fetchall()
        return tuple(
            RedactedTicket(
                ticket_id=UUID(str(row["id"])),
                subject="" if row["subject"] is None else str(row["subject"]),
                body=str(row["body"]),
                historical_category=(
                    None if row["historical_category"] is None else str(row["historical_category"])
                ),
                source_ticket_id=(
                    None if row["source_ticket_id"] is None else str(row["source_ticket_id"])
                ),
            )
            for row in rows
        )

    def load_embeddings(
        self, *, workspace_id: UUID, dataset_id: UUID, provider_version: str
    ) -> Mapping[str, tuple[float, ...]]:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            rows = connection.execute(
                """
                SELECT text_hash, embedding::text AS embedding_text
                FROM application.embedding_cache
                WHERE workspace_id = %s AND dataset_id = %s AND provider_version = %s
                """,
                (workspace_id, dataset_id, provider_version),
            ).fetchall()
        return {
            str(row["text_hash"]): tuple(
                float(value) for value in json.loads(row["embedding_text"])
            )
            for row in rows
        }

    def get_analysis(
        self, *, workspace_id: UUID, analysis_id: UUID
    ) -> CategoryAnalysisResponse | None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            row = connection.execute(
                """
                SELECT result_json
                FROM application.category_analyses
                WHERE workspace_id = %s AND id = %s
                """,
                (workspace_id, analysis_id),
            ).fetchone()
        return None if row is None else CategoryAnalysisResponse.model_validate(row["result_json"])

    def save_analysis(
        self,
        *,
        workspace_id: UUID,
        dataset_id: UUID,
        analysis: CategoryAnalysis,
        response: CategoryAnalysisResponse,
    ) -> None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            # The analysis quotes tickets, so it can't be kept for a dataset deleted meanwhile.
            active = connection.execute(
                "SELECT 1 FROM application.datasets "
                "WHERE workspace_id = %s AND id = %s AND deleted_at IS NULL FOR SHARE",
                (workspace_id, dataset_id),
            ).fetchone()
            if active is None:
                raise DatasetDeleted("The dataset was deleted during the analysis")
            with connection.cursor() as cursor:
                cursor.executemany(
                    """
                    INSERT INTO application.embedding_cache (
                      workspace_id, dataset_id, text_hash, provider_version, embedding
                    )
                    VALUES (%s, %s, %s, %s, %s::vector)
                    ON CONFLICT (dataset_id, text_hash, provider_version) DO NOTHING
                    """,
                    (
                        (
                            workspace_id,
                            dataset_id,
                            item.text_hash,
                            analysis.embedding_version,
                            _vector_literal(item.vector),
                        )
                        for item in analysis.embeddings_to_cache
                    ),
                )
            connection.execute(
                """
                INSERT INTO application.category_analyses (
                  id, workspace_id, dataset_id, dataset_hash, split_seed, pipeline_version,
                  embedding_version, naming_version, stability_score, result_json
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET result_json = EXCLUDED.result_json
                """,
                (
                    analysis.analysis_id,
                    workspace_id,
                    dataset_id,
                    analysis.dataset_hash,
                    analysis.split_seed,
                    analysis.pipeline_version,
                    analysis.embedding_version,
                    analysis.naming_version,
                    analysis.stability_score,
                    Jsonb(response.model_dump(mode="json")),
                ),
            )
            with connection.cursor() as cursor:
                cursor.executemany(
                    """
                    INSERT INTO application.categories (
                      id, workspace_id, dataset_id, analysis_id, category_key, name, disposition,
                      ticket_count, train_count, validation_count, test_count, stability_score,
                      historical_labels_json, representative_ticket_ids
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                      ticket_count = EXCLUDED.ticket_count,
                      validation_count = EXCLUDED.validation_count,
                      test_count = EXCLUDED.test_count
                    """,
                    (
                        (
                            category.category_id,
                            workspace_id,
                            dataset_id,
                            analysis.analysis_id,
                            category.category_key,
                            category.name,
                            category.disposition,
                            category.ticket_count,
                            category.train_count,
                            category.validation_count,
                            category.test_count,
                            category.stability_score,
                            Jsonb(
                                [
                                    {"label": item.label, "train_count": item.train_count}
                                    for item in category.historical_labels
                                ]
                            ),
                            [item.ticket_id for item in category.representative_evidence],
                        )
                        for category in analysis.categories
                    ),
                )
                cursor.executemany(
                    """
                    UPDATE application.tickets
                    SET split = %s, discovered_category_id = %s
                    WHERE workspace_id = %s AND dataset_id = %s AND id = %s
                    """,
                    (
                        (
                            item.split,
                            item.discovered_category_id,
                            workspace_id,
                            dataset_id,
                            item.ticket_id,
                        )
                        for item in analysis.assignments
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


def analysis_response(dataset_id: UUID, analysis: CategoryAnalysis) -> CategoryAnalysisResponse:
    return CategoryAnalysisResponse(
        analysis_id=analysis.analysis_id,
        dataset_id=dataset_id,
        dataset_hash=analysis.dataset_hash,
        split_seed=analysis.split_seed,
        split=CategorySplitResponse(
            train=analysis.split.train,
            validation=analysis.split.validation,
            test=analysis.split.test,
        ),
        pipeline_version=analysis.pipeline_version,
        embedding_version=analysis.embedding_version,
        naming_version=analysis.naming_version,
        stability_score=analysis.stability_score,
        cache_hits=analysis.cache_hits,
        cache_misses=analysis.cache_misses,
        categories=tuple(
            DiscoveredCategoryResponse(
                category_id=category.category_id,
                category_key=category.category_key,
                name=category.name,
                disposition=category.disposition,
                ticket_count=category.ticket_count,
                train_count=category.train_count,
                validation_count=category.validation_count,
                test_count=category.test_count,
                stability_score=category.stability_score,
                historical_labels=tuple(
                    HistoricalLabelResponse(label=item.label, train_count=item.train_count)
                    for item in category.historical_labels
                ),
                representative_evidence=tuple(
                    CategoryEvidenceResponse(
                        ticket_id=item.ticket_id, redacted_text=item.redacted_text
                    )
                    for item in category.representative_evidence
                ),
            )
            for category in analysis.categories
        ),
    )


def _vector_literal(vector: tuple[float, ...]) -> str:
    return "[" + ",".join(format(value, ".12g") for value in vector) + "]"
