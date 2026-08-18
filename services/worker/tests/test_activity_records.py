import asyncio
import hashlib
from dataclasses import replace
from decimal import Decimal
from uuid import UUID

import pytest
from resolvelab_worker.activity_records import (
    BillableUsage,
    InMemoryActivityRecordRepository,
    idempotency_key_for,
    input_hash_for,
)
from resolvelab_worker.temporal_activity import (
    IdempotentStageExecutor,
    IdentifierStageExecutor,
    StageExecution,
)
from resolvelab_worker.temporal_workflow import EvaluationStageInput, EvaluationStageResult

RUN_ID = "20000000-0000-4000-8000-000000000002"


def stage(name: str = "generate_replies_on_holdout") -> EvaluationStageInput:
    return EvaluationStageInput(
        run_id=RUN_ID,
        workspace_id="10000000-0000-4000-8000-000000000001",
        dataset_id="30000000-0000-4000-8000-000000000003",
        configuration_id="configuration-v1",
        stage_name=name,
        prerequisite_result_ids=("a" * 64,),
    )


class MeteredExecutor:
    def __init__(self) -> None:
        self.calls = 0

    async def execute(
        self, activity_input: EvaluationStageInput, attempt: int = 1
    ) -> StageExecution:
        del attempt
        self.calls += 1
        fingerprint = hashlib.sha256(b"one-logical-provider-request").hexdigest()
        return StageExecution(
            result=EvaluationStageResult(
                stage_name=activity_input.stage_name,
                result_id=hashlib.sha256(b"one-logical-result").hexdigest(),
            ),
            usage=BillableUsage(
                request_fingerprint=fingerprint,
                provider="metered-test-provider",
                model="fixture-v1",
                configuration_id="fixture-pricing-v1",
                input_tokens=12,
                output_tokens=7,
                cost_usd=Decimal("0.004200"),
                latency_ms=25,
            ),
        )


class ForcedFailure(RuntimeError):
    pass


class FailingExecutor:
    async def execute(
        self, activity_input: EvaluationStageInput, attempt: int = 1
    ) -> StageExecution:
        del activity_input, attempt
        raise ForcedFailure("synthetic-ticket-body-marker must never be persisted")


def test_idempotency_key_uses_the_versioned_canonical_input() -> None:
    activity_input = stage()
    input_hash = input_hash_for(activity_input)
    key = idempotency_key_for(activity_input, input_hash)

    assert len(input_hash) == len(key) == 64
    assert key == idempotency_key_for(activity_input)
    assert key != idempotency_key_for(replace(activity_input, configuration_id="configuration-v2"))


def test_forced_retry_reuses_one_result_and_one_billable_usage_record() -> None:
    repository = InMemoryActivityRecordRepository()
    delegate = MeteredExecutor()
    executor = IdempotentStageExecutor(repository, delegate)
    activity_input = stage()

    first = asyncio.run(executor.execute(activity_input, attempt=1))
    retried = asyncio.run(executor.execute(activity_input, attempt=2))

    assert first.result == retried.result
    assert retried.usage is None
    assert delegate.calls == 1
    assert len(repository.executions) == 1
    assert len(repository.usage_records) == 1


def test_exhausted_required_activity_creates_one_redacted_dead_letter() -> None:
    repository = InMemoryActivityRecordRepository()
    executor = IdempotentStageExecutor(repository, FailingExecutor())
    activity_input = stage("load_run_configuration")

    for attempt in (1, 2):
        with pytest.raises(ForcedFailure):
            asyncio.run(executor.execute(activity_input, attempt=attempt))
        assert repository.dead_letters == {}

    with pytest.raises(ForcedFailure):
        asyncio.run(executor.execute(activity_input, attempt=3))

    assert len(repository.dead_letters) == 1
    dead_letter = next(iter(repository.dead_letters.values()))
    assert dead_letter.run_state == "failed"
    assert repository.run_states == {UUID(activity_input.run_id): "failed"}
    assert dead_letter.error_class == "ForcedFailure"
    assert "synthetic-ticket-body-marker" not in str(dead_letter.redacted_context)
    assert set(dead_letter.redacted_context) == {
        "activity_name",
        "configuration_id",
        "dataset_id",
        "idempotency_key",
        "implementation_version",
        "input_hash",
        "run_id",
    }


def test_exhausted_optional_activity_returns_warning_reference() -> None:
    repository = InMemoryActivityRecordRepository()
    executor = IdempotentStageExecutor(repository, FailingExecutor())
    activity_input = stage("generate_optional_n8n_template")

    for attempt in (1, 2):
        with pytest.raises(ForcedFailure):
            asyncio.run(executor.execute(activity_input, attempt=attempt))
    final = asyncio.run(executor.execute(activity_input, attempt=3))

    assert final.result.stage_name == "generate_optional_n8n_template"
    assert len(final.result.result_id) == 64
    assert repository.run_states == {UUID(activity_input.run_id): "completed_with_warnings"}

    cleanup = IdempotentStageExecutor(repository, IdentifierStageExecutor())
    asyncio.run(executor_for_stage(cleanup, "schedule_retention_cleanup"))
    assert repository.run_states == {UUID(activity_input.run_id): "completed_with_warnings"}


def test_final_cleanup_marks_a_successful_run_succeeded() -> None:
    repository = InMemoryActivityRecordRepository()
    executor = IdempotentStageExecutor(repository, IdentifierStageExecutor())

    asyncio.run(executor_for_stage(executor, "schedule_retention_cleanup"))

    assert repository.run_states == {UUID(RUN_ID): "succeeded"}


async def executor_for_stage(executor: IdempotentStageExecutor, name: str) -> StageExecution:
    return await executor.execute(stage(name))
