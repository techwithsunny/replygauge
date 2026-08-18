"""Temporal client and worker lifecycle helpers."""

import asyncio
import os
import threading
from dataclasses import dataclass
from datetime import timedelta

from temporalio.client import Client, WorkflowHandle
from temporalio.worker import Worker

from .temporal_activity import EvaluationActivities, EvaluationStageExecutor
from .temporal_workflow import (
    TASK_QUEUE,
    EvaluateDatasetInput,
    EvaluateDatasetResult,
    EvaluateDatasetWorkflow,
)


@dataclass(frozen=True, slots=True)
class TemporalSettings:
    address: str
    namespace: str
    task_queue: str

    @classmethod
    def from_environment(cls) -> "TemporalSettings":
        return cls(
            address=os.getenv("RESOLVELAB_TEMPORAL_ADDRESS", "temporal:7233"),
            namespace=os.getenv("RESOLVELAB_TEMPORAL_NAMESPACE", "default"),
            task_queue=os.getenv("RESOLVELAB_TEMPORAL_TASK_QUEUE", TASK_QUEUE),
        )


class TemporalEvaluationOrchestrator:
    """Application-facing adapter for starting and cancelling durable runs."""

    def __init__(self, client: Client, task_queue: str = TASK_QUEUE) -> None:
        self._client = client
        self._task_queue = task_queue

    async def start(
        self, command: EvaluateDatasetInput
    ) -> WorkflowHandle[EvaluateDatasetWorkflow, EvaluateDatasetResult]:
        return await self._client.start_workflow(
            EvaluateDatasetWorkflow.run,
            command,
            id=f"evaluation:{command.run_id}",
            task_queue=self._task_queue,
        )

    async def cancel(self, run_id: str) -> None:
        await self._client.get_workflow_handle(f"evaluation:{run_id}").cancel()


def build_worker(
    client: Client,
    executor: EvaluationStageExecutor,
    *,
    task_queue: str = TASK_QUEUE,
    graceful_shutdown_timeout: timedelta = timedelta(seconds=10),
) -> Worker:
    activities = EvaluationActivities(executor)
    return Worker(
        client,
        task_queue=task_queue,
        workflows=[EvaluateDatasetWorkflow],
        activities=[activities.run_evaluation_stage],
        graceful_shutdown_timeout=graceful_shutdown_timeout,
    )


async def run_worker_until_stopped(
    stop: threading.Event,
    executor: EvaluationStageExecutor,
    settings: TemporalSettings | None = None,
) -> None:
    resolved = settings or TemporalSettings.from_environment()
    client = await Client.connect(resolved.address, namespace=resolved.namespace)
    worker = build_worker(client, executor, task_queue=resolved.task_queue)
    worker_task = asyncio.create_task(worker.run())
    try:
        await asyncio.to_thread(stop.wait)
    finally:
        await worker.shutdown()
        await worker_task


def run_worker_thread(stop: threading.Event, executor: EvaluationStageExecutor) -> None:
    asyncio.run(run_worker_until_stopped(stop, executor))
