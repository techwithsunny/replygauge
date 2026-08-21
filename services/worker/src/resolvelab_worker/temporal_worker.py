"""Temporal client and worker lifecycle helpers."""

import asyncio
import os
import threading
from dataclasses import dataclass
from datetime import timedelta

from temporalio.client import Client, WorkflowHandle
from temporalio.worker import Worker

from .telemetry import Telemetry, telemetry_hash_salt_from_environment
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
    deployment: str
    api_key: str | None
    tls: bool

    @classmethod
    def from_environment(cls) -> "TemporalSettings":
        environment = os.getenv("RESOLVELAB_ENVIRONMENT", "development")
        deployment = os.getenv("RESOLVELAB_TEMPORAL_DEPLOYMENT", "local").strip().lower()
        api_key = os.getenv("RESOLVELAB_TEMPORAL_API_KEY") or None
        tls = _boolean_environment("RESOLVELAB_TEMPORAL_TLS", False)
        if environment in {"staging", "production"}:
            if deployment == "cloud":
                missing = []
                if api_key is None:
                    missing.append("RESOLVELAB_TEMPORAL_API_KEY")
                if not tls:
                    missing.append("RESOLVELAB_TEMPORAL_TLS=true")
                if missing:
                    raise ValueError(f"{', '.join(missing)} required for Temporal Cloud")
            elif deployment == "private_network":
                if os.getenv("RESOLVELAB_TEMPORAL_ADDRESS", "temporal:7233") != "temporal:7233":
                    raise ValueError(
                        "self-hosted production Temporal must use the private "
                        "temporal:7233 endpoint"
                    )
                if api_key is not None or tls:
                    raise ValueError(
                        "private-network Temporal must not be configured with cloud "
                        "credentials or TLS"
                    )
            else:
                raise ValueError(
                    "RESOLVELAB_TEMPORAL_DEPLOYMENT must be cloud or private_network "
                    "outside local development"
                )
        return cls(
            address=os.getenv("RESOLVELAB_TEMPORAL_ADDRESS", "temporal:7233"),
            namespace=os.getenv("RESOLVELAB_TEMPORAL_NAMESPACE", "default"),
            task_queue=os.getenv("RESOLVELAB_TEMPORAL_TASK_QUEUE", TASK_QUEUE),
            deployment=deployment,
            api_key=api_key,
            tls=tls,
        )


def _boolean_environment(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in {"1", "true", "yes"}:
        return True
    if value in {"0", "false", "no"}:
        return False
    raise ValueError(f"{name} must be true or false")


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
    telemetry: Telemetry | None = None,
    telemetry_hash_salt: str = "resolvelab-local-telemetry-salt",
) -> Worker:
    activities = EvaluationActivities(
        executor,
        telemetry=telemetry,
        telemetry_hash_salt=telemetry_hash_salt,
    )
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
    telemetry: Telemetry | None = None,
) -> None:
    resolved = settings or TemporalSettings.from_environment()
    environment = os.getenv("RESOLVELAB_ENVIRONMENT", "development")
    telemetry_hash_salt = telemetry_hash_salt_from_environment(environment)
    owns_telemetry = telemetry is None
    resolved_telemetry = telemetry or Telemetry.create(
        service_name="resolvelab-worker",
        environment=environment,
        endpoint=os.getenv("RESOLVELAB_OTEL_EXPORTER_OTLP_ENDPOINT") or None,
    )
    client = await Client.connect(
        resolved.address,
        namespace=resolved.namespace,
        api_key=resolved.api_key,
        tls=resolved.tls,
    )
    worker = build_worker(
        client,
        executor,
        task_queue=resolved.task_queue,
        telemetry=resolved_telemetry,
        telemetry_hash_salt=telemetry_hash_salt,
    )
    worker_task = asyncio.create_task(worker.run())
    try:
        await asyncio.to_thread(stop.wait)
    finally:
        await worker.shutdown()
        await worker_task
        if owns_telemetry:
            resolved_telemetry.shutdown()


def run_worker_thread(
    stop: threading.Event,
    executor: EvaluationStageExecutor,
    telemetry: Telemetry | None = None,
) -> None:
    asyncio.run(run_worker_until_stopped(stop, executor, telemetry=telemetry))
