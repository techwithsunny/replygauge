/** Named contract dispatch used by cross-language conformance fixtures. */

import {
  isCanonicalTicket,
  isDatasetContract,
  isErrorResponse,
  isEvidenceCitation,
  isExportContract,
  isMetricContract,
  isModelOutput,
  isPrivacySummary,
  isRunContract,
  isTraceContract,
  isWorkflowCandidate,
} from "./validators";
import type { Validator } from "./validation";

export const contractNames = [
  "canonical_ticket",
  "dataset",
  "privacy_summary",
  "run",
  "workflow_candidate",
  "evidence_citation",
  "model_output",
  "metric",
  "trace",
  "export",
  "error_response",
] as const;
export type ContractName = (typeof contractNames)[number];

export const contractValidators: Readonly<Record<ContractName, Validator<unknown>>> = {
  canonical_ticket: isCanonicalTicket,
  dataset: isDatasetContract,
  privacy_summary: isPrivacySummary,
  run: isRunContract,
  workflow_candidate: isWorkflowCandidate,
  evidence_citation: isEvidenceCitation,
  model_output: isModelOutput,
  metric: isMetricContract,
  trace: isTraceContract,
  export: isExportContract,
  error_response: isErrorResponse,
};

export function isContractName(value: unknown): value is ContractName {
  return typeof value === "string" && contractNames.includes(value as ContractName);
}

export function validateContract(name: unknown, payload: unknown): boolean {
  return isContractName(name) && contractValidators[name](payload);
}
