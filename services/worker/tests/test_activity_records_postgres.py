import asyncio
import hashlib
import os
from decimal import Decimal
from uuid import UUID, uuid4

import psycopg
import pytest
from resolvelab_worker.activity_records import (
    BillableUsage,
    PostgresActivityRecordRepository,
)
from resolvelab_worker.temporal_activity import IdempotentStageExecutor, StageExecution
from resolvelab_worker.temporal_workflow import EvaluationStageInput, EvaluationStageResult

DATABASE_URL = os.getenv(
    "RESOLVELAB_TEST_DATABASE_URL",
    "postgresql://resolvelab:resolvelab-local-only@localhost:5432/resolvelab",
)


class MeteredDatabaseExecutor:
    def __init__(self) -> None:
        self.calls = 0

    async def execute(
        self, activity_input: EvaluationStageInput, attempt: int = 1
    ) -> StageExecution:
        del attempt
        self.calls += 1
        return StageExecution(
            result=EvaluationStageResult(
                stage_name=activity_input.stage_name,
                result_id=hashlib.sha256(b"persisted-logical-result").hexdigest(),
            ),
            usage=BillableUsage(
                request_fingerprint=hashlib.sha256(b"persisted-provider-request").hexdigest(),
                provider="metered-integration-provider",
                model="fixture-v1",
                configuration_id="fixture-pricing-v1",
                input_tokens=10,
                output_tokens=5,
                cost_usd=Decimal("0.002500"),
                latency_ms=20,
            ),
        )


class ExhaustedDatabaseFailure(RuntimeError):
    pass


class FailingDatabaseExecutor:
    async def execute(
        self, activity_input: EvaluationStageInput, attempt: int = 1
    ) -> StageExecution:
        del activity_input, attempt
        raise ExhaustedDatabaseFailure("synthetic-ticket-body-marker")


def _seed_run() -> tuple[str, UUID, UUID, UUID]:
    suffix = uuid4().hex
    user_id = f"wp52-{suffix}"
    workspace_id = uuid4()
    dataset_id = uuid4()
    run_id = uuid4()
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        connection.execute(
            """
            INSERT INTO auth."user" (
              "id", "name", "email", "emailVerified", "createdAt", "updatedAt"
            )
            VALUES (%s, 'WP-5.2 integration', %s, true, now(), now())
            """,
            (user_id, f"{suffix}@example.test"),
        )
        connection.execute(
            "INSERT INTO application.workspaces (id, name, owner_user_id) VALUES (%s, %s, %s)",
            (workspace_id, "WP-5.2 integration", user_id),
        )
        connection.execute(
            "SELECT set_config('resolvelab.workspace_id', %s, false)",
            (str(workspace_id),),
        )
        connection.execute(
            """
            INSERT INTO application.datasets (id, workspace_id, name, source_type)
            VALUES (%s, %s, 'Synthetic integration dataset', 'synthetic')
            """,
            (dataset_id, workspace_id),
        )
        connection.execute(
            """
            INSERT INTO application.evaluation_runs (id, workspace_id, dataset_id, status)
            VALUES (%s, %s, %s, 'running')
            """,
            (run_id, workspace_id, dataset_id),
        )
    return user_id, workspace_id, dataset_id, run_id


def _stage(
    *, workspace_id: UUID, dataset_id: UUID, run_id: UUID, name: str
) -> EvaluationStageInput:
    return EvaluationStageInput(
        run_id=str(run_id),
        workspace_id=str(workspace_id),
        dataset_id=str(dataset_id),
        configuration_id="wp52-integration-v1",
        stage_name=name,
        prerequisite_result_ids=("a" * 64,),
    )


@pytest.mark.integration
def test_postgres_retry_is_one_result_one_usage_and_failure_is_redacted() -> None:
    user_id, workspace_id, dataset_id, run_id = _seed_run()
    repository = PostgresActivityRecordRepository(DATABASE_URL)
    metered = MeteredDatabaseExecutor()
    executor = IdempotentStageExecutor(repository, metered)
    metered_stage = _stage(
        workspace_id=workspace_id,
        dataset_id=dataset_id,
        run_id=run_id,
        name="generate_replies_on_holdout",
    )
    failed_stage = _stage(
        workspace_id=workspace_id,
        dataset_id=dataset_id,
        run_id=run_id,
        name="load_run_configuration",
    )

    try:
        first = asyncio.run(executor.execute(metered_stage, attempt=1))
        repeated = asyncio.run(executor.execute(metered_stage, attempt=2))
        assert first.result == repeated.result
        assert metered.calls == 1

        failing = IdempotentStageExecutor(repository, FailingDatabaseExecutor())
        for attempt in (1, 2, 3):
            with pytest.raises(ExhaustedDatabaseFailure):
                asyncio.run(failing.execute(failed_stage, attempt=attempt))

        with psycopg.connect(DATABASE_URL) as connection:
            connection.execute(
                "SELECT set_config('resolvelab.workspace_id', %s, false)",
                (str(workspace_id),),
            )
            counts = connection.execute(
                """
                SELECT
                  (SELECT count(*) FROM application.activity_executions) AS executions,
                  (SELECT count(*) FROM application.activity_usage_records) AS usage_records,
                  (SELECT count(*) FROM application.dead_letter_items) AS dead_letters
                """
            ).fetchone()
            run_status = connection.execute(
                "SELECT status FROM application.evaluation_runs WHERE id = %s", (run_id,)
            ).fetchone()
            dead_letter = connection.execute(
                """
                SELECT error_class, attempts, redacted_context_json::text
                FROM application.dead_letter_items
                WHERE run_id = %s
                """,
                (run_id,),
            ).fetchone()

        assert counts == (2, 1, 1)
        assert run_status == ("failed",)
        assert dead_letter is not None
        assert dead_letter[0:2] == ("ExhaustedDatabaseFailure", 3)
        assert "synthetic-ticket-body-marker" not in dead_letter[2]
    finally:
        repository.close()
        with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
            connection.execute('DELETE FROM auth."user" WHERE "id" = %s', (user_id,))
