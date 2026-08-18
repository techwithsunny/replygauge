"""Deterministic, identifier-only Temporal orchestration for dataset evaluations."""

from dataclasses import dataclass
from datetime import timedelta
from typing import Literal

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.workflow import ActivityCancellationType

ACTIVITY_NAME = "resolvelab.run_evaluation_stage"
WORKFLOW_NAME = "EvaluateDatasetWorkflow"
TASK_QUEUE = "resolvelab-evaluations-v1"

RetryProfile = Literal["local", "model", "privacy"]


@dataclass(frozen=True, slots=True)
class StageDefinition:
    """Static workflow metadata; never contains ticket content."""

    name: str
    retry_profile: RetryProfile
    start_to_close_seconds: int
    heartbeat_seconds: int | None = None
    expensive: bool = False
    required: bool = True


WORKFLOW_STAGES: tuple[StageDefinition, ...] = (
    StageDefinition("load_run_configuration", "local", 30),
    StageDefinition("validate_upload", "privacy", 60),
    StageDefinition("scan_and_redact", "privacy", 300, heartbeat_seconds=15),
    StageDefinition("persist_redacted_dataset", "local", 120, heartbeat_seconds=15),
    StageDefinition("delete_raw_upload", "local", 60),
    StageDefinition("wait_for_privacy_approval", "privacy", 30),
    StageDefinition("create_deterministic_split", "local", 120),
    StageDefinition("build_or_load_embeddings", "model", 600, heartbeat_seconds=20, expensive=True),
    StageDefinition(
        "discover_and_name_categories", "model", 300, heartbeat_seconds=20, expensive=True
    ),
    StageDefinition("score_automation_opportunities", "local", 120),
    StageDefinition(
        "generate_workflow_candidates", "model", 300, heartbeat_seconds=20, expensive=True
    ),
    StageDefinition("evaluate_routing_on_holdout", "local", 300, heartbeat_seconds=20),
    StageDefinition(
        "generate_replies_on_holdout", "model", 600, heartbeat_seconds=20, expensive=True
    ),
    StageDefinition("evaluate_replies", "model", 600, heartbeat_seconds=20, expensive=True),
    StageDefinition("aggregate_cost_latency_and_quality", "local", 120),
    StageDefinition("generate_implementation_brief", "local", 120),
    StageDefinition("generate_optional_n8n_template", "local", 120, required=False),
    StageDefinition("schedule_retention_cleanup", "local", 60),
)


@dataclass(frozen=True, slots=True)
class EvaluateDatasetInput:
    """Small workflow input safe to persist in Temporal history."""

    run_id: str
    workspace_id: str
    dataset_id: str
    configuration_id: str


@dataclass(frozen=True, slots=True)
class EvaluationStageInput:
    """Activity input made exclusively from identifiers and version metadata."""

    run_id: str
    workspace_id: str
    dataset_id: str
    configuration_id: str
    stage_name: str
    prerequisite_result_ids: tuple[str, ...]
    implementation_version: str = "1.0.0"


@dataclass(frozen=True, slots=True)
class EvaluationStageResult:
    """Immutable reference to a result persisted outside workflow state."""

    stage_name: str
    result_id: str


@dataclass(frozen=True, slots=True)
class EvaluateDatasetResult:
    run_id: str
    final_result_id: str
    completed_stage_count: int


def retry_policy_for(profile: RetryProfile) -> RetryPolicy:
    """Map the specification error matrix to Temporal retry behavior."""

    if profile == "privacy":
        return RetryPolicy(
            maximum_attempts=1,
            non_retryable_error_types=(
                "ValidationFailure",
                "PrivacyFailure",
                "BudgetExceeded",
            ),
        )
    if profile == "model":
        return RetryPolicy(
            initial_interval=timedelta(seconds=2),
            backoff_coefficient=2,
            maximum_interval=timedelta(seconds=30),
            maximum_attempts=2,
            non_retryable_error_types=(
                "ValidationFailure",
                "PrivacyFailure",
                "BudgetExceeded",
            ),
        )
    return RetryPolicy(
        initial_interval=timedelta(seconds=1),
        backoff_coefficient=2,
        maximum_interval=timedelta(seconds=30),
        maximum_attempts=3,
        non_retryable_error_types=(
            "ValidationFailure",
            "PrivacyFailure",
            "BudgetExceeded",
        ),
    )


def stage_definition_for(name: str) -> StageDefinition:
    for stage in WORKFLOW_STAGES:
        if stage.name == name:
            return stage
    raise ValueError("unknown evaluation stage")


@workflow.defn(name=WORKFLOW_NAME)
class EvaluateDatasetWorkflow:
    """Sequence activities while keeping calculation logic out of workflow code."""

    @workflow.run
    async def run(self, command: EvaluateDatasetInput) -> EvaluateDatasetResult:
        result_ids: list[str] = []
        for stage in WORKFLOW_STAGES:
            result = await workflow.execute_activity(
                ACTIVITY_NAME,
                EvaluationStageInput(
                    run_id=command.run_id,
                    workspace_id=command.workspace_id,
                    dataset_id=command.dataset_id,
                    configuration_id=command.configuration_id,
                    stage_name=stage.name,
                    prerequisite_result_ids=tuple(result_ids),
                ),
                result_type=EvaluationStageResult,
                start_to_close_timeout=timedelta(seconds=stage.start_to_close_seconds),
                heartbeat_timeout=(
                    timedelta(seconds=stage.heartbeat_seconds)
                    if stage.heartbeat_seconds is not None
                    else None
                ),
                retry_policy=retry_policy_for(stage.retry_profile),
                cancellation_type=ActivityCancellationType.TRY_CANCEL,
                activity_id=f"{command.run_id}:{stage.name}",
                summary=stage.name.replace("_", " "),
            )
            if result.stage_name != stage.name:
                raise RuntimeError("activity returned a result for a different stage")
            result_ids.append(result.result_id)

        return EvaluateDatasetResult(
            run_id=command.run_id,
            final_result_id=result_ids[-1],
            completed_stage_count=len(result_ids),
        )
