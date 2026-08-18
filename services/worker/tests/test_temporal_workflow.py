import asyncio
from dataclasses import asdict
from datetime import timedelta

from resolvelab_worker.temporal_activity import IdentifierStageExecutor
from resolvelab_worker.temporal_workflow import (
    WORKFLOW_STAGES,
    EvaluateDatasetInput,
    EvaluationStageInput,
    retry_policy_for,
)


def test_temporal_payloads_are_identifier_only() -> None:
    command = EvaluateDatasetInput(
        run_id="run-123",
        workspace_id="workspace-123",
        dataset_id="dataset-123",
        configuration_id="configuration-123",
    )
    stage = EvaluationStageInput(
        **asdict(command),
        stage_name="evaluate_replies",
        prerequisite_result_ids=("result-123",),
    )

    assert set(asdict(command)) == {
        "run_id",
        "workspace_id",
        "dataset_id",
        "configuration_id",
    }
    assert set(asdict(stage)) == {
        "run_id",
        "workspace_id",
        "dataset_id",
        "configuration_id",
        "stage_name",
        "prerequisite_result_ids",
        "implementation_version",
    }
    assert not {"ticket", "ticket_text", "prompt", "response"} & set(asdict(stage))


def test_workflow_sequence_matches_the_specification() -> None:
    assert [stage.name for stage in WORKFLOW_STAGES] == [
        "load_run_configuration",
        "validate_upload",
        "scan_and_redact",
        "persist_redacted_dataset",
        "delete_raw_upload",
        "wait_for_privacy_approval",
        "create_deterministic_split",
        "build_or_load_embeddings",
        "discover_and_name_categories",
        "score_automation_opportunities",
        "generate_workflow_candidates",
        "evaluate_routing_on_holdout",
        "generate_replies_on_holdout",
        "evaluate_replies",
        "aggregate_cost_latency_and_quality",
        "generate_implementation_brief",
        "generate_optional_n8n_template",
        "schedule_retention_cleanup",
    ]


def test_retry_profiles_encode_attempt_limits_and_non_retryable_errors() -> None:
    local = retry_policy_for("local")
    model = retry_policy_for("model")
    privacy = retry_policy_for("privacy")

    assert local.maximum_attempts == 3
    assert local.initial_interval == timedelta(seconds=1)
    assert model.maximum_attempts == 2
    assert model.initial_interval == timedelta(seconds=2)
    assert privacy.maximum_attempts == 1
    for policy in (local, model, privacy):
        assert set(policy.non_retryable_error_types or ()) == {
            "ValidationFailure",
            "PrivacyFailure",
            "BudgetExceeded",
        }


def test_identifier_executor_is_stable_for_retries() -> None:
    executor = IdentifierStageExecutor()
    stage = EvaluationStageInput(
        run_id="run-123",
        workspace_id="workspace-123",
        dataset_id="dataset-123",
        configuration_id="configuration-123",
        stage_name="evaluate_replies",
        prerequisite_result_ids=("result-123",),
    )

    first = asyncio.run(executor.execute(stage)).result
    second = asyncio.run(executor.execute(stage)).result
    assert first == second
