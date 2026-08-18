"""Deterministic, content-free failure scenarios for the public reliability lab."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field


class FailureScenario(StrEnum):
    DEPENDENCY_UNAVAILABLE = "dependency_unavailable"
    MALFORMED_JSON = "malformed_json"
    TIMEOUT = "timeout"
    RATE_LIMIT = "rate_limit"
    INSUFFICIENT_CONFIDENCE = "insufficient_confidence"
    STORAGE_ERROR = "storage_error"
    WORKER_TERMINATION = "worker_termination"


class FailureTraceStep(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    sequence: int = Field(ge=1)
    activity_name: str = Field(pattern=r"^[a-z0-9_]{1,64}$")
    attempt: int = Field(ge=1, le=3)
    status: Literal["retrying", "failed", "succeeded", "routed_to_review"]
    delay_after_ms: int = Field(ge=0, le=30_000)
    error_class: str | None = Field(default=None, pattern=r"^[A-Za-z][A-Za-z0-9]{1,63}$")
    outcome: str = Field(pattern=r"^[a-z0-9_]{1,64}$")
    fallback: Literal["none", "partial_results", "human_review", "fail_run", "resume"]


class FailureLabReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    contract_version: Literal["1.0.0"] = "1.0.0"
    simulation_id: UUID
    scenario: FailureScenario
    injected: Literal[True] = True
    synthetic_only: Literal[True] = True
    label: str = Field(min_length=1, max_length=80)
    summary: str = Field(min_length=1, max_length=240)
    expected_terminal_state: Literal["completed", "completed_with_warnings", "failed"]
    trace: tuple[FailureTraceStep, ...] = Field(min_length=1, max_length=3)


@dataclass(frozen=True, slots=True)
class _ScenarioPlan:
    label: str
    summary: str
    activity_name: str
    error_class: str | None
    maximum_attempts: int
    failed_attempts: int
    delays_ms: tuple[int, ...]
    fallback: Literal["none", "partial_results", "human_review", "fail_run", "resume"]
    terminal_state: Literal["completed", "completed_with_warnings", "failed"]
    final_outcome: str


_PLANS: dict[FailureScenario, _ScenarioPlan] = {
    FailureScenario.DEPENDENCY_UNAVAILABLE: _ScenarioPlan(
        label="Unavailable dependency",
        summary="Three bounded attempts end in a partial result with a visible warning.",
        activity_name="load_dependency",
        error_class="DependencyUnavailable",
        maximum_attempts=3,
        failed_attempts=3,
        delays_ms=(1_000, 2_000),
        fallback="partial_results",
        terminal_state="completed_with_warnings",
        final_outcome="dependency_unavailable",
    ),
    FailureScenario.MALFORMED_JSON: _ScenarioPlan(
        label="Malformed model JSON",
        summary="A deterministic repair and one fresh call fail closed to human review.",
        activity_name="validate_model_output",
        error_class="MalformedModelOutput",
        maximum_attempts=2,
        failed_attempts=2,
        delays_ms=(0,),
        fallback="human_review",
        terminal_state="completed_with_warnings",
        final_outcome="schema_validation_failed",
    ),
    FailureScenario.TIMEOUT: _ScenarioPlan(
        label="Model timeout",
        summary="One retry uses the same request fingerprint before routing to human review.",
        activity_name="generate_draft",
        error_class="ModelCallTimedOut",
        maximum_attempts=2,
        failed_attempts=2,
        delays_ms=(2_000,),
        fallback="human_review",
        terminal_state="completed_with_warnings",
        final_outcome="deadline_exhausted",
    ),
    FailureScenario.RATE_LIMIT: _ScenarioPlan(
        label="Provider rate limit",
        summary="Retry hints are bounded by the run deadline, then partial results are returned.",
        activity_name="call_model_provider",
        error_class="ProviderRateLimited",
        maximum_attempts=3,
        failed_attempts=3,
        delays_ms=(1_000, 2_000),
        fallback="partial_results",
        terminal_state="completed_with_warnings",
        final_outcome="rate_limit_exhausted",
    ),
    FailureScenario.INSUFFICIENT_CONFIDENCE: _ScenarioPlan(
        label="Insufficient confidence",
        summary="The confidence gate does not retry; it routes the synthetic case to review.",
        activity_name="apply_confidence_gate",
        error_class=None,
        maximum_attempts=1,
        failed_attempts=0,
        delays_ms=(),
        fallback="human_review",
        terminal_state="completed_with_warnings",
        final_outcome="confidence_below_threshold",
    ),
    FailureScenario.STORAGE_ERROR: _ScenarioPlan(
        label="Private storage error",
        summary=(
            "A required storage step exhausts its retries and fails the run without data output."
        ),
        activity_name="persist_redacted_dataset",
        error_class="StorageUnavailable",
        maximum_attempts=3,
        failed_attempts=3,
        delays_ms=(1_000, 2_000),
        fallback="fail_run",
        terminal_state="failed",
        final_outcome="required_storage_failed",
    ),
    FailureScenario.WORKER_TERMINATION: _ScenarioPlan(
        label="Worker termination",
        summary=(
            "Temporal retries the identifier-only activity and resumes from its persisted claim."
        ),
        activity_name="evaluate_replies",
        error_class="WorkerTerminated",
        maximum_attempts=2,
        failed_attempts=1,
        delays_ms=(1_000,),
        fallback="resume",
        terminal_state="completed",
        final_outcome="resumed_without_duplicate",
    ),
}


def run_failure_scenario(scenario: FailureScenario) -> FailureLabReport:
    """Run the declarative retry machine without calling a dependency or accepting input."""

    plan = _PLANS[scenario]
    steps: list[FailureTraceStep] = []
    for attempt in range(1, plan.maximum_attempts + 1):
        failed = attempt <= plan.failed_attempts
        is_last = attempt == plan.maximum_attempts
        if failed:
            status: Literal["retrying", "failed", "succeeded", "routed_to_review"] = (
                "failed" if is_last else "retrying"
            )
            delay = 0 if is_last else plan.delays_ms[attempt - 1]
            fallback = plan.fallback if is_last else "none"
            outcome = plan.final_outcome if is_last else "retry_scheduled"
        else:
            delay = 0
            fallback = plan.fallback
            outcome = plan.final_outcome
            status = "routed_to_review" if plan.fallback == "human_review" else "succeeded"
        steps.append(
            FailureTraceStep(
                sequence=attempt,
                activity_name=plan.activity_name,
                attempt=attempt,
                status=status,
                delay_after_ms=delay,
                error_class=plan.error_class if failed else None,
                outcome=outcome,
                fallback=fallback,
            )
        )

    return FailureLabReport(
        simulation_id=uuid5(NAMESPACE_URL, f"resolvelab:failure-lab:{scenario.value}:v1"),
        scenario=scenario,
        label=plan.label,
        summary=plan.summary,
        expected_terminal_state=plan.terminal_state,
        trace=tuple(steps),
    )
