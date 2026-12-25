"""Strict, versioned ReplyGauge wire models."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StringConstraints,
    model_validator,
)

CONTRACT_VERSION = "1.0.0"
ContractVersion = Literal["1.0.0"]

NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=256)]
BodyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)]
SemVer = Annotated[str, StringConstraints(pattern=r"^\d+\.\d+\.\d+$")]
Sha256 = Annotated[str, StringConstraints(pattern=r"^sha256:[a-f0-9]{64}$")]
ErrorCode = Annotated[str, StringConstraints(pattern=r"^[A-Z][A-Z0-9_]{2,63}$")]
UuidString = Annotated[
    str,
    StringConstraints(
        pattern=r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-[89aAbB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$"
    ),
]
Ratio = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False, strict=True)]
NonNegativeFloat = Annotated[float, Field(ge=0, allow_inf_nan=False, strict=True)]
NonNegativeInt = Annotated[int, Field(ge=0, strict=True)]
PositiveInt = Annotated[int, Field(ge=1, strict=True)]


def _validate_aware_datetime(value: str) -> str:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("datetime must include a timezone offset")
    return value


AwareDateTimeString = Annotated[
    str,
    StringConstraints(
        pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
    ),
    AfterValidator(_validate_aware_datetime),
]


class StrictContract(BaseModel):
    """Base class that prevents silent wire-format drift."""

    # Enums intentionally accept their JSON string values. Primitive numeric
    # and boolean fields opt into strict validation individually.
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class DatasetSourceType(StrEnum):
    SYNTHETIC_SAMPLE = "synthetic_sample"
    USER_UPLOAD = "user_upload"
    FIXTURE = "fixture"


class TicketSplit(StrEnum):
    UNASSIGNED = "unassigned"
    TRAIN = "train"
    VALIDATION = "validation"
    TEST = "test"


class PrivacyStatus(StrEnum):
    NOT_REQUIRED = "not_required"
    PENDING = "pending"
    SCANNING = "scanning"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    DELETING = "deleting"
    DELETED = "deleted"


class PrivacyEntityType(StrEnum):
    PERSON = "person"
    EMAIL = "email"
    PHONE = "phone"
    ADDRESS = "address"
    IP_ADDRESS = "ip_address"
    PAYMENT_IDENTIFIER = "payment_identifier"
    ACCOUNT_IDENTIFIER = "account_identifier"
    CREDENTIAL = "secret"
    CUSTOM_PATTERN = "custom_pattern"


class PrivacyScanStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"


class PrivacyApprovalStatus(StrEnum):
    NOT_REQUIRED = "not_required"
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class RunState(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    AWAITING_PRIVACY_APPROVAL = "awaiting_privacy_approval"
    COMPLETED = "completed"
    COMPLETED_WITH_WARNINGS = "completed_with_warnings"
    FAILED = "failed"
    CANCELLED = "cancelled"
    DELETING = "deleting"


class WorkflowTreatment(StrEnum):
    ROUTING = "routing"
    ENRICHMENT = "enrichment"
    DRAFT_REPLY = "draft_reply"
    AUTO_RESOLUTION_CANDIDATE = "auto_resolution_candidate"
    HUMAN_ONLY = "human_only"


class WorkflowErrorPath(StrEnum):
    FAIL_RUN = "fail_run"
    CONTINUE_WITH_WARNING = "continue_with_warning"
    HUMAN_REVIEW = "human_review"


class RiskFlag(StrEnum):
    SECURITY = "security"
    PRIVACY = "privacy"
    BILLING_DISPUTE = "billing_dispute"
    REFUND = "refund"
    LEGAL = "legal"
    SAFETY = "safety"
    ACCOUNT_OWNERSHIP = "account_ownership"
    IDENTITY = "identity"
    SENSITIVE_DATA = "sensitive_data"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class EvidenceSourceType(StrEnum):
    REDACTED_TICKET = "redacted_ticket"
    KNOWLEDGE_ITEM = "knowledge_item"
    AGGREGATE_PATTERN = "aggregate_pattern"


class ModelDecision(StrEnum):
    DRAFT_READY = "draft_ready"
    NEEDS_HUMAN_REVIEW = "needs_human_review"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class MetricStatus(StrEnum):
    MEASURED = "measured"
    ESTIMATED = "estimated"
    HEURISTIC = "heuristic"
    DIRECTIONAL = "directional"
    UNAVAILABLE = "unavailable"


class MetricUnit(StrEnum):
    RATIO = "ratio"
    COUNT = "count"
    USD = "usd"
    MILLISECONDS = "milliseconds"
    SCORE = "score"
    PERCENTAGE_POINTS = "percentage_points"


class TraceStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"
    SKIPPED = "skipped"


class ExportType(StrEnum):
    MARKDOWN_BRIEF = "markdown_brief"
    N8N_TEMPLATE = "n8n_template"


class ExportStatus(StrEnum):
    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"
    DELETED = "deleted"


class LaunchEventName(StrEnum):
    SAMPLE_STARTED = "sample_started"
    SAMPLE_COMPLETED = "sample_completed"
    UPLOAD_FLOW_STARTED = "upload_flow_started"
    UPLOAD_FLOW_COMPLETED = "upload_flow_completed"
    RUN_COMPLETED = "run_completed"
    RUN_FAILED = "run_failed"
    BRIEF_EXPORTED = "brief_exported"
    N8N_EXPORTED = "n8n_exported"
    DELETE_REQUESTED = "delete_requested"
    DELETE_COMPLETED = "delete_completed"
    USEFULNESS_RATED = "usefulness_rated"


class UsefulnessRating(StrEnum):
    YES = "yes"
    PARTLY = "partly"
    NOT_YET = "not_yet"


class CanonicalTicket(StrictContract):
    contract_version: ContractVersion
    ticket_id: ShortText
    body: BodyText
    subject: BodyText | None
    created_at: AwareDateTimeString | None
    category: ShortText | None
    priority: ShortText | None
    status: ShortText | None
    agent_reply: BodyText | None
    resolution_text: BodyText | None
    resolution_minutes: NonNegativeFloat | None
    csat: Annotated[float, Field(ge=0, le=100, allow_inf_nan=False, strict=True)] | None
    knowledge_refs: Annotated[list[ShortText], Field(max_length=50)]
    split: TicketSplit

    @model_validator(mode="after")
    def knowledge_references_are_unique(self) -> Self:
        if len(self.knowledge_refs) != len(set(self.knowledge_refs)):
            raise ValueError("knowledge_refs must be unique")
        return self


class DatasetContract(StrictContract):
    contract_version: ContractVersion
    dataset_id: UuidString
    workspace_id: UuidString | None
    name: ShortText
    source_type: DatasetSourceType
    content_hash: Sha256
    row_count: Annotated[int, Field(ge=1, le=5_000, strict=True)]
    schema_version: SemVer
    privacy_status: PrivacyStatus
    privacy_summary_id: UuidString | None
    raw_delete_due_at: AwareDateTimeString | None
    raw_deleted_at: AwareDateTimeString | None
    retention_delete_due_at: AwareDateTimeString | None
    deleted_at: AwareDateTimeString | None

    @model_validator(mode="after")
    def source_has_required_privacy_boundary(self) -> Self:
        if self.source_type is DatasetSourceType.USER_UPLOAD:
            if self.workspace_id is None or self.raw_delete_due_at is None:
                raise ValueError("user uploads require workspace_id and raw_delete_due_at")
        elif self.privacy_status is not PrivacyStatus.NOT_REQUIRED:
            raise ValueError("synthetic and fixture datasets must use not_required privacy status")
        return self


class PrivacyEntityCount(StrictContract):
    entity_type: PrivacyEntityType
    count: NonNegativeInt


class PrivacySummary(StrictContract):
    contract_version: ContractVersion
    privacy_summary_id: UuidString
    dataset_id: UuidString
    detector_version: SemVer
    scan_status: PrivacyScanStatus
    approval_status: PrivacyApprovalStatus
    scanned_rows: NonNegativeInt
    rows_with_findings: NonNegativeInt
    entity_counts: Annotated[list[PrivacyEntityCount], Field(max_length=9)]
    redacted_example_ticket_ids: Annotated[list[ShortText], Field(max_length=5)]
    has_blocking_findings: StrictBool
    approved_at: AwareDateTimeString | None
    approved_by: UuidString | None

    @model_validator(mode="after")
    def counts_and_approval_are_consistent(self) -> Self:
        if self.rows_with_findings > self.scanned_rows:
            raise ValueError("rows_with_findings cannot exceed scanned_rows")
        entity_types = [item.entity_type for item in self.entity_counts]
        if len(entity_types) != len(set(entity_types)):
            raise ValueError("entity_counts must contain each entity type at most once")
        if self.approval_status is PrivacyApprovalStatus.APPROVED:
            if self.approved_at is None or self.approved_by is None:
                raise ValueError("approved summaries require approver and timestamp")
        elif self.approved_at is not None or self.approved_by is not None:
            raise ValueError("non-approved summaries cannot include approval metadata")
        return self


class PromptVersionReference(StrictContract):
    purpose: ShortText
    version: SemVer


class RunConfiguration(StrictContract):
    configuration_version: SemVer
    dataset_hash: Sha256
    split_seed: Annotated[int, Field(strict=True)]
    code_revision: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{7,64}$")]
    prompt_versions: Annotated[list[PromptVersionReference], Field(max_length=20)]
    model_configuration_id: ShortText
    threshold_configuration_id: ShortText
    budget_limit_usd: NonNegativeFloat


class RunContract(StrictContract):
    contract_version: ContractVersion
    run_id: UuidString
    workspace_id: UuidString | None
    dataset_id: UuidString
    status: RunState
    configuration: RunConfiguration
    cost_used_usd: NonNegativeFloat
    warning_count: NonNegativeInt
    failure_code: ErrorCode | None
    started_at: AwareDateTimeString | None
    completed_at: AwareDateTimeString | None
    cancelled_at: AwareDateTimeString | None

    @model_validator(mode="after")
    def lifecycle_fields_match_state(self) -> Self:
        completed_states = {
            RunState.COMPLETED,
            RunState.COMPLETED_WITH_WARNINGS,
            RunState.FAILED,
        }
        if self.status in completed_states and self.completed_at is None:
            raise ValueError("completed and failed states require completed_at")
        if self.status is RunState.COMPLETED_WITH_WARNINGS and self.warning_count == 0:
            raise ValueError("completed_with_warnings requires at least one warning")
        if self.status is RunState.FAILED and self.failure_code is None:
            raise ValueError("failed runs require failure_code")
        if self.status is RunState.CANCELLED and self.cancelled_at is None:
            raise ValueError("cancelled runs require cancelled_at")
        return self


class WorkflowStep(StrictContract):
    step_id: ShortText
    activity_name: ShortText
    input_fields: Annotated[list[ShortText], Field(min_length=1, max_length=50)]
    output_fields: Annotated[list[ShortText], Field(min_length=1, max_length=50)]
    required_evidence: Annotated[list[EvidenceSourceType], Field(max_length=3)]
    timeout_seconds: Annotated[int, Field(ge=1, le=3_600, strict=True)]
    on_error: WorkflowErrorPath
    requires_human_approval: StrictBool


class WorkflowThresholds(StrictContract):
    minimum_evidence_coverage: Ratio
    minimum_confidence_score: Ratio


class WorkflowCandidate(StrictContract):
    contract_version: ContractVersion
    workflow_candidate_id: UuidString
    run_id: UuidString
    category_id: UuidString
    version: SemVer
    treatment: WorkflowTreatment
    summary: NonEmptyText
    reasons_for_automation: Annotated[list[NonEmptyText], Field(max_length=20)]
    reasons_against_automation: Annotated[list[NonEmptyText], Field(max_length=20)]
    risk_flags: Annotated[list[RiskFlag], Field(max_length=10)]
    thresholds: WorkflowThresholds
    steps: Annotated[list[WorkflowStep], Field(min_length=1, max_length=30)]


class EvidenceCitation(StrictContract):
    contract_version: ContractVersion
    evidence_id: ShortText
    source_type: EvidenceSourceType
    source_id: ShortText
    redacted_excerpt: Annotated[str, StringConstraints(max_length=1_000)] | None
    claim_ids: Annotated[list[ShortText], Field(min_length=1, max_length=50)]


class ConfidenceComponents(StrictContract):
    retrieval_coverage: Ratio
    answer_consistency: Ratio
    validation_score: Ratio
    risk_penalty: Ratio
    overall_score: Ratio


class ModelOutput(StrictContract):
    contract_version: ContractVersion
    draft: BodyText | None
    citations: Annotated[list[EvidenceCitation], Field(max_length=50)]
    decision: ModelDecision
    risk_flags: Annotated[list[RiskFlag], Field(max_length=10)]
    missing_information: Annotated[list[NonEmptyText], Field(max_length=20)]
    confidence_components: ConfidenceComponents

    @model_validator(mode="after")
    def decision_has_required_evidence(self) -> Self:
        if self.decision is ModelDecision.DRAFT_READY:
            if self.draft is None or not self.citations:
                raise ValueError("draft_ready requires a draft and at least one citation")
            if self.missing_information:
                raise ValueError("draft_ready cannot contain missing_information")
        if self.decision is ModelDecision.INSUFFICIENT_EVIDENCE and not self.missing_information:
            raise ValueError("insufficient_evidence requires missing_information")
        return self


class MetricContract(StrictContract):
    contract_version: ContractVersion
    metric_id: UuidString
    run_id: UuidString
    workflow_candidate_id: UuidString | None
    name: ShortText
    value: Annotated[float, Field(allow_inf_nan=False, strict=True)] | None
    unit: MetricUnit
    status: MetricStatus
    sample_size: NonNegativeInt
    definition_version: SemVer
    formula: NonEmptyText

    @model_validator(mode="after")
    def availability_matches_value(self) -> Self:
        if self.status is MetricStatus.UNAVAILABLE and self.value is not None:
            raise ValueError("unavailable metrics must have a null value")
        if self.status is not MetricStatus.UNAVAILABLE and self.value is None:
            raise ValueError("available metrics require a numeric value")
        return self


class SchemaSummary(StrictContract):
    name: ShortText
    fields: Annotated[list[ShortText], Field(max_length=100)]


class TraceContract(StrictContract):
    contract_version: ContractVersion
    trace_id: UuidString
    run_id: UuidString
    workflow_id: ShortText
    activity_id: ShortText
    parent_activity_id: ShortText | None
    activity_name: ShortText
    attempt: PositiveInt
    status: TraceStatus
    started_at: AwareDateTimeString | None
    ended_at: AwareDateTimeString | None
    duration_ms: NonNegativeFloat | None
    input_schema: SchemaSummary
    output_schema: SchemaSummary | None
    prompt_version: SemVer | None
    model_configuration_id: ShortText | None
    input_tokens: NonNegativeInt | None
    output_tokens: NonNegativeInt | None
    cost_usd: NonNegativeFloat | None
    error_class: ShortText | None


class ExportContract(StrictContract):
    contract_version: ContractVersion
    export_id: UuidString
    run_id: UuidString
    export_type: ExportType
    status: ExportStatus
    template_version: SemVer
    object_key: NonEmptyText | None
    checksum: Sha256 | None
    created_at: AwareDateTimeString
    expires_at: AwareDateTimeString
    requires_review: Literal[True]

    @model_validator(mode="after")
    def ready_exports_have_artifact_metadata(self) -> Self:
        if self.status is ExportStatus.READY and (self.object_key is None or self.checksum is None):
            raise ValueError("ready exports require object_key and checksum")
        return self


class LaunchEventContract(StrictContract):
    contract_version: ContractVersion
    event_name: LaunchEventName
    rating: UsefulnessRating | None

    @model_validator(mode="after")
    def rating_matches_event(self) -> Self:
        if self.event_name is LaunchEventName.USEFULNESS_RATED:
            if self.rating is None:
                raise ValueError("usefulness_rated requires a rating")
        elif self.rating is not None:
            raise ValueError("only usefulness_rated can include a rating")
        return self


class ErrorDetail(StrictContract):
    field: NonEmptyText | None
    code: ErrorCode
    message: NonEmptyText


class ErrorResponse(StrictContract):
    contract_version: ContractVersion
    code: ErrorCode
    message: NonEmptyText
    retryable: StrictBool
    request_id: UuidString
    details: Annotated[list[ErrorDetail], Field(max_length=50)]
