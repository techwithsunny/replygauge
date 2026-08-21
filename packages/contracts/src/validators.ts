/** Strict runtime validators corresponding to the exported wire interfaces. */

import {
  contractVersion,
  datasetSourceTypes,
  evidenceSourceTypes,
  exportStatuses,
  exportTypes,
  launchEventNames,
  metricStatuses,
  metricUnits,
  modelDecisions,
  privacyApprovalStatuses,
  privacyEntityTypes,
  privacyScanStatuses,
  privacyStatuses,
  riskFlags,
  runStates,
  ticketSplits,
  traceStatuses,
  usefulnessRatings,
  workflowErrorPaths,
  workflowTreatments,
  type CanonicalTicket,
  type ConfidenceComponents,
  type DatasetContract,
  type ErrorDetail,
  type ErrorResponse,
  type EvidenceCitation,
  type ExportContract,
  type LaunchEventContract,
  type MetricContract,
  type ModelOutput,
  type PrivacyEntityCount,
  type PrivacySummary,
  type PromptVersionReference,
  type RunConfiguration,
  type RunContract,
  type SchemaSummary,
  type TraceContract,
  type WorkflowCandidate,
  type WorkflowStep,
  type WorkflowThresholds,
} from "./contracts";
import {
  hasExactKeys,
  hasUniqueValues,
  isArrayOf,
  isAwareDateTime,
  isBodyText,
  isBoundedString,
  isCodeRevision,
  isEnumValue,
  isErrorCode,
  isFiniteNumber,
  isIntegerInRange,
  isNonEmptyText,
  isNonNegativeInteger,
  isNonNegativeNumber,
  isNullable,
  isNumberInRange,
  isPositiveInteger,
  isRecord,
  isSemVer,
  isSha256,
  isShortText,
  isUuid,
  type Validator,
} from "./validation";

function hasContractVersion(value: unknown): value is typeof contractVersion {
  return value === contractVersion;
}

function isBoolean(value: unknown): value is boolean {
  return typeof value === "boolean";
}

function isLiteralTrue(value: unknown): value is true {
  return value === true;
}

function isBoundedArray<T>(
  value: unknown,
  validator: Validator<T>,
  minimum: number,
  maximum: number,
): value is readonly T[] {
  return isArrayOf(value, validator) && value.length >= minimum && value.length <= maximum;
}

export function isCanonicalTicket(value: unknown): value is CanonicalTicket {
  if (!isRecord(value)) {
    return false;
  }

  return (
    hasExactKeys(value, [
      "contract_version",
      "ticket_id",
      "body",
      "subject",
      "created_at",
      "category",
      "priority",
      "status",
      "agent_reply",
      "resolution_text",
      "resolution_minutes",
      "csat",
      "knowledge_refs",
      "split",
    ]) &&
    hasContractVersion(value.contract_version) &&
    isShortText(value.ticket_id) &&
    isBodyText(value.body) &&
    isNullable(value.subject, isBodyText) &&
    isNullable(value.created_at, isAwareDateTime) &&
    isNullable(value.category, isShortText) &&
    isNullable(value.priority, isShortText) &&
    isNullable(value.status, isShortText) &&
    isNullable(value.agent_reply, isBodyText) &&
    isNullable(value.resolution_text, isBodyText) &&
    isNullable(value.resolution_minutes, isNonNegativeNumber) &&
    isNullable(value.csat, (item): item is number => isNumberInRange(item, 0, 100)) &&
    isBoundedArray(value.knowledge_refs, isShortText, 0, 50) &&
    hasUniqueValues(value.knowledge_refs) &&
    isEnumValue(value.split, ticketSplits)
  );
}

export function isDatasetContract(value: unknown): value is DatasetContract {
  if (!isRecord(value)) {
    return false;
  }

  const structurallyValid =
    hasExactKeys(value, [
      "contract_version",
      "dataset_id",
      "workspace_id",
      "name",
      "source_type",
      "content_hash",
      "row_count",
      "schema_version",
      "privacy_status",
      "privacy_summary_id",
      "raw_delete_due_at",
      "raw_deleted_at",
      "retention_delete_due_at",
      "deleted_at",
    ]) &&
    hasContractVersion(value.contract_version) &&
    isUuid(value.dataset_id) &&
    isNullable(value.workspace_id, isUuid) &&
    isShortText(value.name) &&
    isEnumValue(value.source_type, datasetSourceTypes) &&
    isSha256(value.content_hash) &&
    isIntegerInRange(value.row_count, 1, 5_000) &&
    isSemVer(value.schema_version) &&
    isEnumValue(value.privacy_status, privacyStatuses) &&
    isNullable(value.privacy_summary_id, isUuid) &&
    isNullable(value.raw_delete_due_at, isAwareDateTime) &&
    isNullable(value.raw_deleted_at, isAwareDateTime) &&
    isNullable(value.retention_delete_due_at, isAwareDateTime) &&
    isNullable(value.deleted_at, isAwareDateTime);

  if (!structurallyValid) {
    return false;
  }

  if (value.source_type === "user_upload") {
    return value.workspace_id !== null && value.raw_delete_due_at !== null;
  }
  return value.privacy_status === "not_required";
}

function isPrivacyEntityCount(value: unknown): value is PrivacyEntityCount {
  return (
    isRecord(value) &&
    hasExactKeys(value, ["entity_type", "count"]) &&
    isEnumValue(value.entity_type, privacyEntityTypes) &&
    isNonNegativeInteger(value.count)
  );
}

export function isPrivacySummary(value: unknown): value is PrivacySummary {
  if (!isRecord(value)) {
    return false;
  }

  const structurallyValid =
    hasExactKeys(value, [
      "contract_version",
      "privacy_summary_id",
      "dataset_id",
      "detector_version",
      "scan_status",
      "approval_status",
      "scanned_rows",
      "rows_with_findings",
      "entity_counts",
      "redacted_example_ticket_ids",
      "has_blocking_findings",
      "approved_at",
      "approved_by",
    ]) &&
    hasContractVersion(value.contract_version) &&
    isUuid(value.privacy_summary_id) &&
    isUuid(value.dataset_id) &&
    isSemVer(value.detector_version) &&
    isEnumValue(value.scan_status, privacyScanStatuses) &&
    isEnumValue(value.approval_status, privacyApprovalStatuses) &&
    isNonNegativeInteger(value.scanned_rows) &&
    isNonNegativeInteger(value.rows_with_findings) &&
    isBoundedArray(value.entity_counts, isPrivacyEntityCount, 0, 9) &&
    isBoundedArray(value.redacted_example_ticket_ids, isShortText, 0, 5) &&
    isBoolean(value.has_blocking_findings) &&
    isNullable(value.approved_at, isAwareDateTime) &&
    isNullable(value.approved_by, isUuid);

  if (!structurallyValid) {
    return false;
  }

  const candidate = value as unknown as PrivacySummary;
  if (candidate.rows_with_findings > candidate.scanned_rows) {
    return false;
  }

  if (!hasUniqueValues(candidate.entity_counts.map((item) => item.entity_type))) {
    return false;
  }

  if (candidate.approval_status === "approved") {
    return candidate.approved_at !== null && candidate.approved_by !== null;
  }
  return candidate.approved_at === null && candidate.approved_by === null;
}

function isPromptVersionReference(value: unknown): value is PromptVersionReference {
  return (
    isRecord(value) &&
    hasExactKeys(value, ["purpose", "version"]) &&
    isShortText(value.purpose) &&
    isSemVer(value.version)
  );
}

function isRunConfiguration(value: unknown): value is RunConfiguration {
  return (
    isRecord(value) &&
    hasExactKeys(value, [
      "configuration_version",
      "dataset_hash",
      "split_seed",
      "code_revision",
      "prompt_versions",
      "model_configuration_id",
      "threshold_configuration_id",
      "budget_limit_usd",
    ]) &&
    isSemVer(value.configuration_version) &&
    isSha256(value.dataset_hash) &&
    Number.isInteger(value.split_seed) &&
    isCodeRevision(value.code_revision) &&
    isBoundedArray(value.prompt_versions, isPromptVersionReference, 0, 20) &&
    isShortText(value.model_configuration_id) &&
    isShortText(value.threshold_configuration_id) &&
    isNonNegativeNumber(value.budget_limit_usd)
  );
}

export function isRunContract(value: unknown): value is RunContract {
  if (!isRecord(value)) {
    return false;
  }

  const structurallyValid =
    hasExactKeys(value, [
      "contract_version",
      "run_id",
      "workspace_id",
      "dataset_id",
      "status",
      "configuration",
      "cost_used_usd",
      "warning_count",
      "failure_code",
      "started_at",
      "completed_at",
      "cancelled_at",
    ]) &&
    hasContractVersion(value.contract_version) &&
    isUuid(value.run_id) &&
    isNullable(value.workspace_id, isUuid) &&
    isUuid(value.dataset_id) &&
    isEnumValue(value.status, runStates) &&
    isRunConfiguration(value.configuration) &&
    isNonNegativeNumber(value.cost_used_usd) &&
    isNonNegativeInteger(value.warning_count) &&
    isNullable(value.failure_code, isErrorCode) &&
    isNullable(value.started_at, isAwareDateTime) &&
    isNullable(value.completed_at, isAwareDateTime) &&
    isNullable(value.cancelled_at, isAwareDateTime);

  if (!structurallyValid) {
    return false;
  }

  const candidate = value as unknown as RunContract;
  if (["completed", "completed_with_warnings", "failed"].includes(candidate.status)) {
    if (candidate.completed_at === null) {
      return false;
    }
  }
  if (candidate.status === "completed_with_warnings" && candidate.warning_count === 0) {
    return false;
  }
  if (candidate.status === "failed" && candidate.failure_code === null) {
    return false;
  }
  return candidate.status !== "cancelled" || candidate.cancelled_at !== null;
}

function isWorkflowStep(value: unknown): value is WorkflowStep {
  return (
    isRecord(value) &&
    hasExactKeys(value, [
      "step_id",
      "activity_name",
      "input_fields",
      "output_fields",
      "required_evidence",
      "timeout_seconds",
      "on_error",
      "requires_human_approval",
    ]) &&
    isShortText(value.step_id) &&
    isShortText(value.activity_name) &&
    isBoundedArray(value.input_fields, isShortText, 1, 50) &&
    isBoundedArray(value.output_fields, isShortText, 1, 50) &&
    isBoundedArray(
      value.required_evidence,
      (item): item is (typeof evidenceSourceTypes)[number] =>
        isEnumValue(item, evidenceSourceTypes),
      0,
      3,
    ) &&
    isIntegerInRange(value.timeout_seconds, 1, 3_600) &&
    isEnumValue(value.on_error, workflowErrorPaths) &&
    isBoolean(value.requires_human_approval)
  );
}

function isWorkflowThresholds(value: unknown): value is WorkflowThresholds {
  return (
    isRecord(value) &&
    hasExactKeys(value, ["minimum_evidence_coverage", "minimum_confidence_score"]) &&
    isNumberInRange(value.minimum_evidence_coverage, 0, 1) &&
    isNumberInRange(value.minimum_confidence_score, 0, 1)
  );
}

export function isWorkflowCandidate(value: unknown): value is WorkflowCandidate {
  return (
    isRecord(value) &&
    hasExactKeys(value, [
      "contract_version",
      "workflow_candidate_id",
      "run_id",
      "category_id",
      "version",
      "treatment",
      "summary",
      "reasons_for_automation",
      "reasons_against_automation",
      "risk_flags",
      "thresholds",
      "steps",
    ]) &&
    hasContractVersion(value.contract_version) &&
    isUuid(value.workflow_candidate_id) &&
    isUuid(value.run_id) &&
    isUuid(value.category_id) &&
    isSemVer(value.version) &&
    isEnumValue(value.treatment, workflowTreatments) &&
    isNonEmptyText(value.summary) &&
    isBoundedArray(value.reasons_for_automation, isNonEmptyText, 0, 20) &&
    isBoundedArray(value.reasons_against_automation, isNonEmptyText, 0, 20) &&
    isBoundedArray(
      value.risk_flags,
      (item): item is (typeof riskFlags)[number] => isEnumValue(item, riskFlags),
      0,
      10,
    ) &&
    isWorkflowThresholds(value.thresholds) &&
    isBoundedArray(value.steps, isWorkflowStep, 1, 30)
  );
}

export function isEvidenceCitation(value: unknown): value is EvidenceCitation {
  return (
    isRecord(value) &&
    hasExactKeys(value, [
      "contract_version",
      "evidence_id",
      "source_type",
      "source_id",
      "redacted_excerpt",
      "claim_ids",
    ]) &&
    hasContractVersion(value.contract_version) &&
    isShortText(value.evidence_id) &&
    isEnumValue(value.source_type, evidenceSourceTypes) &&
    isShortText(value.source_id) &&
    isNullable(value.redacted_excerpt, (item): item is string => isBoundedString(item, 1_000)) &&
    isBoundedArray(value.claim_ids, isShortText, 1, 50)
  );
}

function isConfidenceComponents(value: unknown): value is ConfidenceComponents {
  return (
    isRecord(value) &&
    hasExactKeys(value, [
      "retrieval_coverage",
      "answer_consistency",
      "validation_score",
      "risk_penalty",
      "overall_score",
    ]) &&
    isNumberInRange(value.retrieval_coverage, 0, 1) &&
    isNumberInRange(value.answer_consistency, 0, 1) &&
    isNumberInRange(value.validation_score, 0, 1) &&
    isNumberInRange(value.risk_penalty, 0, 1) &&
    isNumberInRange(value.overall_score, 0, 1)
  );
}

export function isModelOutput(value: unknown): value is ModelOutput {
  if (!isRecord(value)) {
    return false;
  }

  const structurallyValid =
    hasExactKeys(value, [
      "contract_version",
      "draft",
      "citations",
      "decision",
      "risk_flags",
      "missing_information",
      "confidence_components",
    ]) &&
    hasContractVersion(value.contract_version) &&
    isNullable(value.draft, isBodyText) &&
    isBoundedArray(value.citations, isEvidenceCitation, 0, 50) &&
    isEnumValue(value.decision, modelDecisions) &&
    isBoundedArray(
      value.risk_flags,
      (item): item is (typeof riskFlags)[number] => isEnumValue(item, riskFlags),
      0,
      10,
    ) &&
    isBoundedArray(value.missing_information, isNonEmptyText, 0, 20) &&
    isConfidenceComponents(value.confidence_components);

  if (!structurallyValid) {
    return false;
  }

  const candidate = value as unknown as ModelOutput;
  if (candidate.decision === "draft_ready") {
    return (
      candidate.draft !== null &&
      candidate.citations.length > 0 &&
      candidate.missing_information.length === 0
    );
  }
  return candidate.decision !== "insufficient_evidence" || candidate.missing_information.length > 0;
}

export function isMetricContract(value: unknown): value is MetricContract {
  if (!isRecord(value)) {
    return false;
  }

  const structurallyValid =
    hasExactKeys(value, [
      "contract_version",
      "metric_id",
      "run_id",
      "workflow_candidate_id",
      "name",
      "value",
      "unit",
      "status",
      "sample_size",
      "definition_version",
      "formula",
    ]) &&
    hasContractVersion(value.contract_version) &&
    isUuid(value.metric_id) &&
    isUuid(value.run_id) &&
    isNullable(value.workflow_candidate_id, isUuid) &&
    isShortText(value.name) &&
    isNullable(value.value, isFiniteNumber) &&
    isEnumValue(value.unit, metricUnits) &&
    isEnumValue(value.status, metricStatuses) &&
    isNonNegativeInteger(value.sample_size) &&
    isSemVer(value.definition_version) &&
    isNonEmptyText(value.formula);

  if (!structurallyValid) {
    return false;
  }
  return value.status === "unavailable" ? value.value === null : value.value !== null;
}

function isSchemaSummary(value: unknown): value is SchemaSummary {
  return (
    isRecord(value) &&
    hasExactKeys(value, ["name", "fields"]) &&
    isShortText(value.name) &&
    isBoundedArray(value.fields, isShortText, 0, 100)
  );
}

export function isTraceContract(value: unknown): value is TraceContract {
  return (
    isRecord(value) &&
    hasExactKeys(value, [
      "contract_version",
      "trace_id",
      "run_id",
      "workflow_id",
      "activity_id",
      "parent_activity_id",
      "activity_name",
      "attempt",
      "status",
      "started_at",
      "ended_at",
      "duration_ms",
      "input_schema",
      "output_schema",
      "prompt_version",
      "model_configuration_id",
      "input_tokens",
      "output_tokens",
      "cost_usd",
      "error_class",
    ]) &&
    hasContractVersion(value.contract_version) &&
    isUuid(value.trace_id) &&
    isUuid(value.run_id) &&
    isShortText(value.workflow_id) &&
    isShortText(value.activity_id) &&
    isNullable(value.parent_activity_id, isShortText) &&
    isShortText(value.activity_name) &&
    isPositiveInteger(value.attempt) &&
    isEnumValue(value.status, traceStatuses) &&
    isNullable(value.started_at, isAwareDateTime) &&
    isNullable(value.ended_at, isAwareDateTime) &&
    isNullable(value.duration_ms, isNonNegativeNumber) &&
    isSchemaSummary(value.input_schema) &&
    isNullable(value.output_schema, isSchemaSummary) &&
    isNullable(value.prompt_version, isSemVer) &&
    isNullable(value.model_configuration_id, isShortText) &&
    isNullable(value.input_tokens, isNonNegativeInteger) &&
    isNullable(value.output_tokens, isNonNegativeInteger) &&
    isNullable(value.cost_usd, isNonNegativeNumber) &&
    isNullable(value.error_class, isShortText)
  );
}

export function isExportContract(value: unknown): value is ExportContract {
  if (!isRecord(value)) {
    return false;
  }

  const structurallyValid =
    hasExactKeys(value, [
      "contract_version",
      "export_id",
      "run_id",
      "export_type",
      "status",
      "template_version",
      "object_key",
      "checksum",
      "created_at",
      "expires_at",
      "requires_review",
    ]) &&
    hasContractVersion(value.contract_version) &&
    isUuid(value.export_id) &&
    isUuid(value.run_id) &&
    isEnumValue(value.export_type, exportTypes) &&
    isEnumValue(value.status, exportStatuses) &&
    isSemVer(value.template_version) &&
    isNullable(value.object_key, isNonEmptyText) &&
    isNullable(value.checksum, isSha256) &&
    isAwareDateTime(value.created_at) &&
    isAwareDateTime(value.expires_at) &&
    isLiteralTrue(value.requires_review);

  if (!structurallyValid) {
    return false;
  }
  return value.status !== "ready" || (value.object_key !== null && value.checksum !== null);
}

export function isLaunchEventContract(value: unknown): value is LaunchEventContract {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, ["contract_version", "event_name", "rating"]) ||
    !hasContractVersion(value.contract_version) ||
    !isEnumValue(value.event_name, launchEventNames) ||
    !isNullable(value.rating, (item): item is LaunchEventContract["rating"] =>
      isEnumValue(item, usefulnessRatings),
    )
  ) {
    return false;
  }

  return value.event_name === "usefulness_rated" ? value.rating !== null : value.rating === null;
}

function isErrorDetail(value: unknown): value is ErrorDetail {
  return (
    isRecord(value) &&
    hasExactKeys(value, ["field", "code", "message"]) &&
    isNullable(value.field, isNonEmptyText) &&
    isErrorCode(value.code) &&
    isNonEmptyText(value.message)
  );
}

export function isErrorResponse(value: unknown): value is ErrorResponse {
  return (
    isRecord(value) &&
    hasExactKeys(value, [
      "contract_version",
      "code",
      "message",
      "retryable",
      "request_id",
      "details",
    ]) &&
    hasContractVersion(value.contract_version) &&
    isErrorCode(value.code) &&
    isNonEmptyText(value.message) &&
    isBoolean(value.retryable) &&
    isUuid(value.request_id) &&
    isBoundedArray(value.details, isErrorDetail, 0, 50)
  );
}
