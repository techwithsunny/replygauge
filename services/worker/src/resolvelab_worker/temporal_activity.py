"""Temporal activity boundary for application-owned evaluation stage services."""

import asyncio
import hashlib
from contextlib import suppress
from typing import Protocol

from temporalio import activity

from .temporal_workflow import ACTIVITY_NAME, EvaluationStageInput, EvaluationStageResult


class EvaluationStageExecutor(Protocol):
    """Domain adapter implemented without exposing Temporal types."""

    async def execute(self, stage: EvaluationStageInput) -> EvaluationStageResult: ...


class IdentifierStageExecutor:
    """Stable local adapter used until WP-5.2 persists idempotent stage records."""

    async def execute(self, stage: EvaluationStageInput) -> EvaluationStageResult:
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
        return EvaluationStageResult(stage_name=stage.stage_name, result_id=result_id)


class EvaluationActivities:
    """Register one typed activity whose stage policy is owned by the workflow."""

    def __init__(self, executor: EvaluationStageExecutor) -> None:
        self._executor = executor

    @activity.defn(name=ACTIVITY_NAME)
    async def run_evaluation_stage(self, stage: EvaluationStageInput) -> EvaluationStageResult:
        heartbeat_details = {
            "run_id": stage.run_id,
            "stage_name": stage.stage_name,
        }
        activity.heartbeat(heartbeat_details)
        execution = asyncio.create_task(self._executor.execute(stage))
        try:
            while not execution.done():
                done, _ = await asyncio.wait((execution,), timeout=5)
                if done:
                    break
                activity.heartbeat(heartbeat_details)
            return await execution
        finally:
            if not execution.done():
                execution.cancel()
                with suppress(asyncio.CancelledError):
                    await execution
