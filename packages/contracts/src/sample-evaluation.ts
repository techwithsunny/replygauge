/** Aggregate-only response from the deterministic public sample runner. */

import {
  contractVersion,
  riskFlags,
  workflowTreatments,
  type ContractVersion,
  type DatasetContract,
  type MetricContract,
  type RiskFlag,
  type RunContract,
  type TraceContract,
  type WorkflowCandidate,
  type WorkflowTreatment,
} from "./contracts";
import {
  hasExactKeys,
  isArrayOf,
  isEnumValue,
  isNonEmptyText,
  isNonNegativeInteger,
  isNumberInRange,
  isRecord,
  isUuid,
} from "./validation";
import {
  isDatasetContract,
  isMetricContract,
  isRunContract,
  isTraceContract,
  isWorkflowCandidate,
} from "./validators";

export interface SplitSummary {
  readonly train: number;
  readonly validation: number;
  readonly test: number;
}

export interface CategorySummary {
  readonly category_id: string;
  readonly category_key: string;
  readonly display_name: string;
  readonly ticket_count: number;
  readonly split: SplitSummary;
  readonly treatment: WorkflowTreatment;
  readonly mandatory_review: boolean;
  readonly risk_flags: readonly RiskFlag[];
  readonly explanation: string;
}

export interface CandidateScore {
  readonly evaluation_split: "test";
  readonly evaluated_tickets: number;
  readonly evidence_coverage: number;
  readonly safe_decision_accuracy: number;
  readonly passed: boolean;
}

export interface RunnerDisclosure {
  readonly orchestration_mode: "deterministic_in_process";
  readonly model_calls: 0;
  readonly contains_ticket_text: false;
  readonly timing_kind: "deterministic_estimate";
  readonly limitations: readonly string[];
}

export interface SampleEvaluationReport {
  readonly contract_version: ContractVersion;
  readonly fixture_version: "1.0.0";
  readonly methodology_version: "1.0.0";
  readonly dataset: DatasetContract;
  readonly run: RunContract;
  readonly split: SplitSummary;
  readonly categories: readonly CategorySummary[];
  readonly workflow_candidate: WorkflowCandidate;
  readonly candidate_score: CandidateScore;
  readonly metrics: readonly MetricContract[];
  readonly traces: readonly TraceContract[];
  readonly disclosure: RunnerDisclosure;
}

function isSplitSummary(value: unknown): value is SplitSummary {
  return (
    isRecord(value) &&
    hasExactKeys(value, ["train", "validation", "test"]) &&
    isNonNegativeInteger(value.train) &&
    isNonNegativeInteger(value.validation) &&
    isNonNegativeInteger(value.test)
  );
}

function isCategorySummary(value: unknown): value is CategorySummary {
  return (
    isRecord(value) &&
    hasExactKeys(value, [
      "category_id",
      "category_key",
      "display_name",
      "ticket_count",
      "split",
      "treatment",
      "mandatory_review",
      "risk_flags",
      "explanation",
    ]) &&
    isUuid(value.category_id) &&
    isNonEmptyText(value.category_key) &&
    isNonEmptyText(value.display_name) &&
    isNonNegativeInteger(value.ticket_count) &&
    value.ticket_count > 0 &&
    isSplitSummary(value.split) &&
    value.split.train + value.split.validation + value.split.test === value.ticket_count &&
    isEnumValue(value.treatment, workflowTreatments) &&
    typeof value.mandatory_review === "boolean" &&
    isArrayOf(value.risk_flags, (item): item is RiskFlag => isEnumValue(item, riskFlags)) &&
    isNonEmptyText(value.explanation)
  );
}

function isCandidateScore(value: unknown): value is CandidateScore {
  return (
    isRecord(value) &&
    hasExactKeys(value, [
      "evaluation_split",
      "evaluated_tickets",
      "evidence_coverage",
      "safe_decision_accuracy",
      "passed",
    ]) &&
    value.evaluation_split === "test" &&
    isNonNegativeInteger(value.evaluated_tickets) &&
    value.evaluated_tickets > 0 &&
    isNumberInRange(value.evidence_coverage, 0, 1) &&
    isNumberInRange(value.safe_decision_accuracy, 0, 1) &&
    typeof value.passed === "boolean"
  );
}

function isRunnerDisclosure(value: unknown): value is RunnerDisclosure {
  return (
    isRecord(value) &&
    hasExactKeys(value, [
      "orchestration_mode",
      "model_calls",
      "contains_ticket_text",
      "timing_kind",
      "limitations",
    ]) &&
    value.orchestration_mode === "deterministic_in_process" &&
    value.model_calls === 0 &&
    value.contains_ticket_text === false &&
    value.timing_kind === "deterministic_estimate" &&
    isArrayOf(value.limitations, isNonEmptyText)
  );
}

export function isSampleEvaluationReport(value: unknown): value is SampleEvaluationReport {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, [
      "contract_version",
      "fixture_version",
      "methodology_version",
      "dataset",
      "run",
      "split",
      "categories",
      "workflow_candidate",
      "candidate_score",
      "metrics",
      "traces",
      "disclosure",
    ])
  ) {
    return false;
  }

  const structurallyValid =
    value.contract_version === contractVersion &&
    value.fixture_version === "1.0.0" &&
    value.methodology_version === "1.0.0" &&
    isDatasetContract(value.dataset) &&
    isRunContract(value.run) &&
    isSplitSummary(value.split) &&
    isArrayOf(value.categories, isCategorySummary) &&
    value.categories.length > 0 &&
    isWorkflowCandidate(value.workflow_candidate) &&
    isCandidateScore(value.candidate_score) &&
    isArrayOf(value.metrics, isMetricContract) &&
    value.metrics.length > 0 &&
    isArrayOf(value.traces, isTraceContract) &&
    value.traces.length > 0 &&
    isRunnerDisclosure(value.disclosure);

  if (!structurallyValid) {
    return false;
  }

  const candidate = value as unknown as SampleEvaluationReport;
  return (
    candidate.dataset.dataset_id === candidate.run.dataset_id &&
    candidate.run.run_id === candidate.workflow_candidate.run_id &&
    candidate.metrics.every((metric) => metric.run_id === candidate.run.run_id) &&
    candidate.traces.every((trace) => trace.run_id === candidate.run.run_id) &&
    candidate.categories.reduce((total, category) => total + category.ticket_count, 0) ===
      candidate.dataset.row_count &&
    candidate.split.train + candidate.split.validation + candidate.split.test ===
      candidate.dataset.row_count
  );
}
