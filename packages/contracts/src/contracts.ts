/** Versioned ResolveLab wire types. JSON field names intentionally use snake_case. */

export const contractVersion = "1.0.0" as const;
export type ContractVersion = typeof contractVersion;

export const datasetSourceTypes = ["synthetic_sample", "user_upload", "fixture"] as const;
export type DatasetSourceType = (typeof datasetSourceTypes)[number];

export const ticketSplits = ["unassigned", "train", "validation", "test"] as const;
export type TicketSplit = (typeof ticketSplits)[number];

export const privacyStatuses = [
  "not_required",
  "pending",
  "scanning",
  "awaiting_approval",
  "approved",
  "rejected",
  "deleting",
  "deleted",
] as const;
export type PrivacyStatus = (typeof privacyStatuses)[number];

export const privacyEntityTypes = [
  "person",
  "email",
  "phone",
  "address",
  "ip_address",
  "payment_identifier",
  "account_identifier",
  "secret",
  "custom_pattern",
] as const;
export type PrivacyEntityType = (typeof privacyEntityTypes)[number];

export const privacyScanStatuses = ["pending", "completed", "failed"] as const;
export type PrivacyScanStatus = (typeof privacyScanStatuses)[number];

export const privacyApprovalStatuses = ["not_required", "pending", "approved", "rejected"] as const;
export type PrivacyApprovalStatus = (typeof privacyApprovalStatuses)[number];

export const runStates = [
  "queued",
  "running",
  "awaiting_privacy_approval",
  "completed",
  "completed_with_warnings",
  "failed",
  "cancelled",
  "deleting",
] as const;
export type RunState = (typeof runStates)[number];

export const workflowTreatments = [
  "routing",
  "enrichment",
  "draft_reply",
  "auto_resolution_candidate",
  "human_only",
] as const;
export type WorkflowTreatment = (typeof workflowTreatments)[number];

export const workflowErrorPaths = ["fail_run", "continue_with_warning", "human_review"] as const;
export type WorkflowErrorPath = (typeof workflowErrorPaths)[number];

export const riskFlags = [
  "security",
  "privacy",
  "billing_dispute",
  "refund",
  "legal",
  "safety",
  "account_ownership",
  "identity",
  "sensitive_data",
  "insufficient_evidence",
] as const;
export type RiskFlag = (typeof riskFlags)[number];

export const evidenceSourceTypes = [
  "redacted_ticket",
  "knowledge_item",
  "aggregate_pattern",
] as const;
export type EvidenceSourceType = (typeof evidenceSourceTypes)[number];

export const modelDecisions = [
  "draft_ready",
  "needs_human_review",
  "insufficient_evidence",
] as const;
export type ModelDecision = (typeof modelDecisions)[number];

export const metricStatuses = [
  "measured",
  "estimated",
  "heuristic",
  "directional",
  "unavailable",
] as const;
export type MetricStatus = (typeof metricStatuses)[number];

export const metricUnits = [
  "ratio",
  "count",
  "usd",
  "milliseconds",
  "score",
  "percentage_points",
] as const;
export type MetricUnit = (typeof metricUnits)[number];

export const traceStatuses = [
  "queued",
  "running",
  "succeeded",
  "failed",
  "cancelled",
  "retrying",
  "skipped",
] as const;
export type TraceStatus = (typeof traceStatuses)[number];

export const exportTypes = ["markdown_brief", "n8n_template"] as const;
export type ExportType = (typeof exportTypes)[number];

export const exportStatuses = ["pending", "ready", "failed", "deleted"] as const;
export type ExportStatus = (typeof exportStatuses)[number];

export const launchEventNames = [
  "sample_started",
  "sample_completed",
  "upload_flow_started",
  "upload_flow_completed",
  "run_completed",
  "run_failed",
  "brief_exported",
  "n8n_exported",
  "delete_requested",
  "delete_completed",
  "usefulness_rated",
] as const;
export type LaunchEventName = (typeof launchEventNames)[number];

export const usefulnessRatings = ["yes", "partly", "not_yet"] as const;
export type UsefulnessRating = (typeof usefulnessRatings)[number];

export interface CanonicalTicket {
  readonly contract_version: ContractVersion;
  readonly ticket_id: string;
  readonly body: string;
  readonly subject: string | null;
  readonly created_at: string | null;
  readonly category: string | null;
  readonly priority: string | null;
  readonly status: string | null;
  readonly agent_reply: string | null;
  readonly resolution_text: string | null;
  readonly resolution_minutes: number | null;
  readonly csat: number | null;
  readonly knowledge_refs: readonly string[];
  readonly split: TicketSplit;
}

export interface DatasetContract {
  readonly contract_version: ContractVersion;
  readonly dataset_id: string;
  readonly workspace_id: string | null;
  readonly name: string;
  readonly source_type: DatasetSourceType;
  readonly content_hash: string;
  readonly row_count: number;
  readonly schema_version: string;
  readonly privacy_status: PrivacyStatus;
  readonly privacy_summary_id: string | null;
  readonly raw_delete_due_at: string | null;
  readonly raw_deleted_at: string | null;
  readonly retention_delete_due_at: string | null;
  readonly deleted_at: string | null;
}

export interface PrivacyEntityCount {
  readonly entity_type: PrivacyEntityType;
  readonly count: number;
}

export interface PrivacySummary {
  readonly contract_version: ContractVersion;
  readonly privacy_summary_id: string;
  readonly dataset_id: string;
  readonly detector_version: string;
  readonly scan_status: PrivacyScanStatus;
  readonly approval_status: PrivacyApprovalStatus;
  readonly scanned_rows: number;
  readonly rows_with_findings: number;
  readonly entity_counts: readonly PrivacyEntityCount[];
  readonly redacted_example_ticket_ids: readonly string[];
  readonly has_blocking_findings: boolean;
  readonly approved_at: string | null;
  readonly approved_by: string | null;
}

export interface PromptVersionReference {
  readonly purpose: string;
  readonly version: string;
}

export interface RunConfiguration {
  readonly configuration_version: string;
  readonly dataset_hash: string;
  readonly split_seed: number;
  readonly code_revision: string;
  readonly prompt_versions: readonly PromptVersionReference[];
  readonly model_configuration_id: string;
  readonly threshold_configuration_id: string;
  readonly budget_limit_usd: number;
}

export interface RunContract {
  readonly contract_version: ContractVersion;
  readonly run_id: string;
  readonly workspace_id: string | null;
  readonly dataset_id: string;
  readonly status: RunState;
  readonly configuration: RunConfiguration;
  readonly cost_used_usd: number;
  readonly warning_count: number;
  readonly failure_code: string | null;
  readonly started_at: string | null;
  readonly completed_at: string | null;
  readonly cancelled_at: string | null;
}

export interface WorkflowStep {
  readonly step_id: string;
  readonly activity_name: string;
  readonly input_fields: readonly string[];
  readonly output_fields: readonly string[];
  readonly required_evidence: readonly EvidenceSourceType[];
  readonly timeout_seconds: number;
  readonly on_error: WorkflowErrorPath;
  readonly requires_human_approval: boolean;
}

export interface WorkflowThresholds {
  readonly minimum_evidence_coverage: number;
  readonly minimum_confidence_score: number;
}

export interface WorkflowCandidate {
  readonly contract_version: ContractVersion;
  readonly workflow_candidate_id: string;
  readonly run_id: string;
  readonly category_id: string;
  readonly version: string;
  readonly treatment: WorkflowTreatment;
  readonly summary: string;
  readonly reasons_for_automation: readonly string[];
  readonly reasons_against_automation: readonly string[];
  readonly risk_flags: readonly RiskFlag[];
  readonly thresholds: WorkflowThresholds;
  readonly steps: readonly WorkflowStep[];
}

export interface EvidenceCitation {
  readonly contract_version: ContractVersion;
  readonly evidence_id: string;
  readonly source_type: EvidenceSourceType;
  readonly source_id: string;
  readonly redacted_excerpt: string | null;
  readonly claim_ids: readonly string[];
}

export interface ConfidenceComponents {
  readonly retrieval_coverage: number;
  readonly answer_consistency: number;
  readonly validation_score: number;
  readonly risk_penalty: number;
  readonly overall_score: number;
}

export interface ModelOutput {
  readonly contract_version: ContractVersion;
  readonly draft: string | null;
  readonly citations: readonly EvidenceCitation[];
  readonly decision: ModelDecision;
  readonly risk_flags: readonly RiskFlag[];
  readonly missing_information: readonly string[];
  readonly confidence_components: ConfidenceComponents;
}

export interface MetricContract {
  readonly contract_version: ContractVersion;
  readonly metric_id: string;
  readonly run_id: string;
  readonly workflow_candidate_id: string | null;
  readonly name: string;
  readonly value: number | null;
  readonly unit: MetricUnit;
  readonly status: MetricStatus;
  readonly sample_size: number;
  readonly definition_version: string;
  readonly formula: string;
}

export interface SchemaSummary {
  readonly name: string;
  readonly fields: readonly string[];
}

export interface TraceContract {
  readonly contract_version: ContractVersion;
  readonly trace_id: string;
  readonly run_id: string;
  readonly workflow_id: string;
  readonly activity_id: string;
  readonly parent_activity_id: string | null;
  readonly activity_name: string;
  readonly attempt: number;
  readonly status: TraceStatus;
  readonly started_at: string | null;
  readonly ended_at: string | null;
  readonly duration_ms: number | null;
  readonly input_schema: SchemaSummary;
  readonly output_schema: SchemaSummary | null;
  readonly prompt_version: string | null;
  readonly model_configuration_id: string | null;
  readonly input_tokens: number | null;
  readonly output_tokens: number | null;
  readonly cost_usd: number | null;
  readonly error_class: string | null;
}

export interface ExportContract {
  readonly contract_version: ContractVersion;
  readonly export_id: string;
  readonly run_id: string;
  readonly export_type: ExportType;
  readonly status: ExportStatus;
  readonly template_version: string;
  readonly object_key: string | null;
  readonly checksum: string | null;
  readonly created_at: string;
  readonly expires_at: string;
  readonly requires_review: true;
}

export interface LaunchEventContract {
  readonly contract_version: ContractVersion;
  readonly event_name: LaunchEventName;
  readonly rating: UsefulnessRating | null;
}

export interface ErrorDetail {
  readonly field: string | null;
  readonly code: string;
  readonly message: string;
}

export interface ErrorResponse {
  readonly contract_version: ContractVersion;
  readonly code: string;
  readonly message: string;
  readonly retryable: boolean;
  readonly request_id: string;
  readonly details: readonly ErrorDetail[];
}
