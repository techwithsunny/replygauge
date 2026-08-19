"""Temporal activity boundary for application-owned evaluation stage services."""

import asyncio
import hashlib
from contextlib import suppress
from dataclasses import dataclass
from typing import Protocol

from temporalio import activity

from .activity_records import (
    ActivityRecordRepository,
    BillableUsage,
    idempotency_key_for,
    input_hash_for,
    safe_error_class,
)
from .telemetry import Telemetry, inert_telemetry, workspace_hash
from .temporal_workflow import (
    ACTIVITY_NAME,
    EvaluationStageInput,
    EvaluationStageResult,
    retry_policy_for,
    stage_definition_for,
)


@dataclass(frozen=True, slots=True)
class StageExecution:
    result: EvaluationStageResult
    usage: BillableUsage | None = None


class EvaluationStageExecutor(Protocol):
    """Domain adapter implemented without exposing Temporal types."""

    async def execute(self, stage: EvaluationStageInput, attempt: int = 1) -> StageExecution: ...


class IdentifierStageExecutor:
    """Stable account-free delegate whose output is persisted by the idempotent wrapper."""

    async def execute(self, stage: EvaluationStageInput, attempt: int = 1) -> StageExecution:
        del attempt
        fingerprint = "\x1f".join(
            (
                stage.run_id,
                stage.stage_name,
                stage.configuration_id,
                stage.implementation_version,
                *stage.prerequisite_result_ids,
            )
        )
        result_id = hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()
        return StageExecution(
            result=EvaluationStageResult(stage_name=stage.stage_name, result_id=result_id)
        )


class IdempotentStageExecutor:
    """Persist ownership before executing a billable or mutating stage."""

    def __init__(
        self,
        repository: ActivityRecordRepository,
        delegate: EvaluationStageExecutor,
    ) -> None:
        self._repository = repository
        self._delegate = delegate

    async def execute(self, stage: EvaluationStageInput, attempt: int = 1) -> StageExecution:
        input_hash = input_hash_for(stage)
        idempotency_key = idempotency_key_for(stage, input_hash)
        claim = await asyncio.to_thread(
            self._repository.claim,
            stage=stage,
            input_hash=input_hash,
            idempotency_key=idempotency_key,
            attempt=attempt,
        )
        if claim.result_id is not None:
            return StageExecution(
                result=EvaluationStageResult(
                    stage_name=stage.stage_name,
                    result_id=claim.result_id,
                )
            )

        definition = stage_definition_for(stage.stage_name)
        policy = retry_policy_for(definition.retry_profile)
        try:
            execution = await self._delegate.execute(stage, attempt)
            await asyncio.to_thread(
                self._repository.complete,
                stage=stage,
                claim=claim,
                result_id=execution.result.result_id,
                usage=execution.usage,
            )
            return execution
        except Exception as error:
            error_class = safe_error_class(error)
            non_retryable = error_class in set(policy.non_retryable_error_types or ())
            exhausted = non_retryable or attempt >= policy.maximum_attempts
            dead_letter = await asyncio.to_thread(
                self._repository.fail,
                stage=stage,
                claim=claim,
                input_hash=input_hash,
                idempotency_key=idempotency_key,
                error_class=error_class,
                attempt=attempt,
                exhausted=exhausted,
                required=definition.required,
            )
            if dead_letter is not None and not definition.required:
                result_id = hashlib.sha256(str(dead_letter.dead_letter_id).encode()).hexdigest()
                return StageExecution(
                    result=EvaluationStageResult(
                        stage_name=stage.stage_name,
                        result_id=result_id,
                    )
                )
            raise


class EvaluationActivities:
    """Register one typed activity whose stage policy is owned by the workflow."""

    def __init__(
        self,
        executor: EvaluationStageExecutor,
        *,
        telemetry: Telemetry | None = None,
        telemetry_hash_salt: str = "resolvelab-local-telemetry-salt",
    ) -> None:
        self._executor = executor
        self._telemetry = telemetry or inert_telemetry("resolvelab-worker")
        self._telemetry_hash_salt = telemetry_hash_salt

    @activity.defn(name=ACTIVITY_NAME)
    async def run_evaluation_stage(self, stage: EvaluationStageInput) -> EvaluationStageResult:
        info = activity.info()
        with self._telemetry.measured_span(
            "temporal.activity.run_evaluation_stage",
            {
                "resolvelab.run.id": stage.run_id,
                "resolvelab.workspace.hash": workspace_hash(
                    stage.workspace_id, self._telemetry_hash_salt
                ),
                "temporal.activity.attempt": info.attempt,
                "temporal.activity.name": stage.stage_name,
                "temporal.workflow.id": info.workflow_id,
            },
            kind="activity",
        ):
            return await self._run_evaluation_stage(stage, attempt=info.attempt)

    async def _run_evaluation_stage(
        self, stage: EvaluationStageInput, *, attempt: int
    ) -> EvaluationStageResult:
        heartbeat_details = {
            "run_id": stage.run_id,
            "stage_name": stage.stage_name,
        }
        activity.heartbeat(heartbeat_details)
        execution = asyncio.create_task(self._executor.execute(stage, attempt))
        try:
            while not execution.done():
                done, _ = await asyncio.wait((execution,), timeout=5)
                if done:
                    break
                activity.heartbeat(heartbeat_details)
            return (await execution).result
        finally:
            if not execution.done():
                execution.cancel()
                with suppress(asyncio.CancelledError):
                    await execution
