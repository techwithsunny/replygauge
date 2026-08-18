import asyncio
import os
from datetime import timedelta
from uuid import uuid4

import pytest
from resolvelab_worker.temporal_activity import IdentifierStageExecutor, StageExecution
from resolvelab_worker.temporal_worker import TemporalEvaluationOrchestrator, build_worker
from resolvelab_worker.temporal_workflow import (
    WORKFLOW_STAGES,
    EvaluateDatasetInput,
    EvaluationStageInput,
)
from temporalio.client import Client, WorkflowFailureError


class GatedExecutor(IdentifierStageExecutor):
    def __init__(self) -> None:
        self.started_expensive = asyncio.Event()
        self.release = asyncio.Event()
        self.executed: list[str] = []

    async def execute(self, stage: EvaluationStageInput, attempt: int = 1) -> StageExecution:
        del attempt
        self.executed.append(stage.stage_name)
        if stage.stage_name == "build_or_load_embeddings":
            self.started_expensive.set()
            await self.release.wait()
        return await super().execute(stage)


def _command(run_id: str) -> EvaluateDatasetInput:
    return EvaluateDatasetInput(
        run_id=run_id,
        workspace_id="workspace-integration",
        dataset_id="dataset-integration",
        configuration_id="configuration-integration",
    )


async def _client() -> Client:
    return await Client.connect(os.getenv("RESOLVELAB_TEMPORAL_ADDRESS", "localhost:7233"))


@pytest.mark.integration
@pytest.mark.anyio
async def test_worker_restart_resumes_an_evaluation() -> None:
    client = await _client()
    task_queue = f"restart-{uuid4()}"
    first_executor = GatedExecutor()
    first_worker = build_worker(
        client,
        first_executor,
        task_queue=task_queue,
        graceful_shutdown_timeout=timedelta(0),
    )
    first_worker_task = asyncio.create_task(first_worker.run())
    orchestrator = TemporalEvaluationOrchestrator(client, task_queue)
    handle = await orchestrator.start(_command(str(uuid4())))

    await asyncio.wait_for(first_executor.started_expensive.wait(), timeout=15)
    await first_worker.shutdown()
    await first_worker_task

    second_executor = IdentifierStageExecutor()
    second_worker = build_worker(client, second_executor, task_queue=task_queue)
    second_worker_task = asyncio.create_task(second_worker.run())
    try:
        result = await asyncio.wait_for(handle.result(), timeout=45)
    finally:
        await second_worker.shutdown()
        await second_worker_task

    assert result.run_id == handle.id.removeprefix("evaluation:")
    assert result.completed_stage_count == len(WORKFLOW_STAGES)


@pytest.mark.integration
@pytest.mark.anyio
async def test_cancellation_stops_new_expensive_activities_and_history_is_safe() -> None:
    client = await _client()
    task_queue = f"cancel-{uuid4()}"
    executor = GatedExecutor()
    worker = build_worker(client, executor, task_queue=task_queue)
    worker_task = asyncio.create_task(worker.run())
    orchestrator = TemporalEvaluationOrchestrator(client, task_queue)
    marker_that_must_not_enter_history = "synthetic-ticket-body-marker"
    command = _command(str(uuid4()))
    handle = await orchestrator.start(command)

    await asyncio.wait_for(executor.started_expensive.wait(), timeout=15)
    await orchestrator.cancel(command.run_id)
    with pytest.raises(WorkflowFailureError):
        await asyncio.wait_for(handle.result(), timeout=15)

    history = await handle.fetch_history()
    await worker.shutdown()
    await worker_task

    assert executor.executed[-1] == "build_or_load_embeddings"
    assert "discover_and_name_categories" not in executor.executed
    assert marker_that_must_not_enter_history not in history.to_json()
