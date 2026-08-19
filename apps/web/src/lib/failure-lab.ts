export const failureScenarios = [
  "dependency_unavailable",
  "malformed_json",
  "timeout",
  "rate_limit",
  "insufficient_confidence",
  "storage_error",
  "worker_termination",
] as const;

export type FailureScenario = (typeof failureScenarios)[number];

export interface FailureTraceStep {
  readonly sequence: number;
  readonly activity_name: string;
  readonly attempt: number;
  readonly status: "retrying" | "failed" | "succeeded" | "routed_to_review";
  readonly delay_after_ms: number;
  readonly error_class: string | null;
  readonly outcome: string;
  readonly fallback: "none" | "partial_results" | "human_review" | "fail_run" | "resume";
}

export interface FailureLabReport {
  readonly contract_version: "1.0.0";
  readonly simulation_id: string;
  readonly scenario: FailureScenario;
  readonly injected: true;
  readonly synthetic_only: true;
  readonly label: string;
  readonly summary: string;
  readonly expected_terminal_state: "completed" | "completed_with_warnings" | "failed";
  readonly trace: readonly FailureTraceStep[];
}

export function isFailureScenario(value: string): value is FailureScenario {
  return (failureScenarios as readonly string[]).includes(value);
}

export function isFailureLabReport(value: unknown): value is FailureLabReport {
  if (!isRecord(value) || Object.keys(value).length !== 9) return false;
  return (
    value.contract_version === "1.0.0" &&
    typeof value.simulation_id === "string" &&
    typeof value.scenario === "string" &&
    isFailureScenario(value.scenario) &&
    value.injected === true &&
    value.synthetic_only === true &&
    typeof value.label === "string" &&
    typeof value.summary === "string" &&
    ["completed", "completed_with_warnings", "failed"].includes(
      String(value.expected_terminal_state),
    ) &&
    Array.isArray(value.trace) &&
    value.trace.length >= 1 &&
    value.trace.length <= 3 &&
    value.trace.every(isFailureTraceStep)
  );
}

function isFailureTraceStep(value: unknown): value is FailureTraceStep {
  if (!isRecord(value) || Object.keys(value).length !== 8) return false;
  return (
    Number.isInteger(value.sequence) &&
    Number(value.sequence) >= 1 &&
    typeof value.activity_name === "string" &&
    Number.isInteger(value.attempt) &&
    Number(value.attempt) >= 1 &&
    ["retrying", "failed", "succeeded", "routed_to_review"].includes(String(value.status)) &&
    Number.isInteger(value.delay_after_ms) &&
    Number(value.delay_after_ms) >= 0 &&
    (value.error_class === null || typeof value.error_class === "string") &&
    typeof value.outcome === "string" &&
    ["none", "partial_results", "human_review", "fail_run", "resume"].includes(
      String(value.fallback),
    )
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
