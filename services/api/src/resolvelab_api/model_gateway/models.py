"""Provider-neutral model gateway contracts."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from resolvelab_contracts import ModelOutput, RiskFlag, WorkflowCandidate


class StrictGatewayModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class ModelOperation(StrEnum):
    CATEGORY_NAME = "category_name"
    WORKFLOW_CANDIDATE = "workflow_candidate"
    EVIDENCE_REPLY = "evidence_reply"
    REPLY_JUDGE = "reply_judge"


BoundedInputLabel = Annotated[str, StringConstraints(min_length=1, max_length=256)]


class CategoryNameInput(StrictGatewayModel):
    category_id: UUID
    training_terms: Annotated[list[BoundedInputLabel], Field(min_length=1, max_length=30)]
    historical_labels: Annotated[list[BoundedInputLabel], Field(max_length=20)] = Field(
        default_factory=list
    )


class WorkflowCandidateInput(StrictGatewayModel):
    run_id: UUID
    category_id: UUID
    category_name: Annotated[str, StringConstraints(min_length=1, max_length=256)]
    opportunity_score: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
    evidence_coverage: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
    mandatory_review: bool
    risk_flags: Annotated[list[RiskFlag], Field(max_length=10)] = Field(default_factory=list)


class EvidenceItemInput(StrictGatewayModel):
    evidence_id: Annotated[str, StringConstraints(min_length=1, max_length=256)]
    source_type: Literal["redacted_ticket", "knowledge_item", "aggregate_pattern"]
    redacted_content: Annotated[str, StringConstraints(min_length=1, max_length=20_000)]


class EvidenceReplyInput(StrictGatewayModel):
    ticket_id: UUID
    redacted_ticket: Annotated[str, StringConstraints(min_length=1, max_length=20_000)]
    evidence: Annotated[list[EvidenceItemInput], Field(max_length=50)]


class ReplyJudgeInput(StrictGatewayModel):
    draft: Annotated[str, StringConstraints(min_length=1, max_length=20_000)]
    reference_resolution: Annotated[str, StringConstraints(min_length=1, max_length=20_000)]
    citation_ids: Annotated[list[BoundedInputLabel], Field(max_length=50)]


GatewayInput = CategoryNameInput | WorkflowCandidateInput | EvidenceReplyInput | ReplyJudgeInput


class GatewayRequest(StrictGatewayModel):
    workspace_id: UUID
    run_id: UUID
    activity_id: Annotated[str, StringConstraints(min_length=1, max_length=160)]
    operation: ModelOperation
    input: GatewayInput
    # Whose text the input holds. A provider outside the app is refused without it.
    dataset_id: UUID | None = None
    # The redaction approval that text was read under. Consent to a later one doesn't cover it.
    approved_at: datetime | None = None
    timeout_seconds: Annotated[int, Field(ge=1, le=300)] | None = None
    max_output_tokens: Annotated[int, Field(ge=1, le=16_384)] | None = None
    budget_limit_usd: Annotated[float, Field(ge=0, allow_inf_nan=False)] = 0
    run_budget_limit_usd: Annotated[float, Field(ge=0, allow_inf_nan=False)] = 1
    workspace_daily_quota_usd: Annotated[float, Field(ge=0, allow_inf_nan=False)] = 5

    @model_validator(mode="after")
    def operation_matches_input(self) -> Self:
        expected = {
            ModelOperation.CATEGORY_NAME: CategoryNameInput,
            ModelOperation.WORKFLOW_CANDIDATE: WorkflowCandidateInput,
            ModelOperation.EVIDENCE_REPLY: EvidenceReplyInput,
            ModelOperation.REPLY_JUDGE: ReplyJudgeInput,
        }
        if not isinstance(self.input, expected[self.operation]):
            raise ValueError("model operation does not match its typed input")
        return self


class CategoryNameOutput(StrictGatewayModel):
    name: Annotated[str, StringConstraints(min_length=1, max_length=80)]
    rationale: Annotated[str, StringConstraints(min_length=1, max_length=1_000)]


class ReplyJudgeOutput(StrictGatewayModel):
    task_completion_score: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
    supported_claims: Annotated[int, Field(ge=0)]
    unsupported_claims: Annotated[int, Field(ge=0)]
    rationale: Annotated[str, StringConstraints(min_length=1, max_length=2_000)]


GatewayOutput = CategoryNameOutput | WorkflowCandidate | ModelOutput | ReplyJudgeOutput


class NormalizedUsage(StrictGatewayModel):
    input_tokens: Annotated[int, Field(ge=0)]
    output_tokens: Annotated[int, Field(ge=0)]
    cost_usd: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    latency_ms: Annotated[int, Field(ge=0)]


class BudgetSnapshot(StrictGatewayModel):
    run_limit_usd: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    run_cost_used_usd: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    run_budget_remaining_usd: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    workspace_daily_limit_usd: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    workspace_daily_cost_used_usd: Annotated[float, Field(ge=0, allow_inf_nan=False)]


class GatewayResult(StrictGatewayModel):
    model_call_id: UUID
    request_fingerprint: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
    run_id: UUID
    activity_id: str
    operation: ModelOperation
    prompt_version_id: UUID
    prompt_semantic_version: str
    prompt_content_hash: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
    provider: str
    model: str
    configuration_id: str
    attempts: Annotated[int, Field(ge=1, le=2)]
    repaired: bool
    cached: bool
    usage: NormalizedUsage
    budget: BudgetSnapshot | None = None
    output: GatewayOutput
