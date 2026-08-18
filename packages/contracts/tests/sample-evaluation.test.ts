import { describe, expect, it } from "vitest";

import { isSampleEvaluationReport } from "../src";
import { readFixture } from "./fixtures";

function reportFixture(): Record<string, unknown> {
  const dataset = readFixture("valid/dataset.json") as Record<string, unknown>;
  const run = readFixture("valid/run.json") as Record<string, unknown>;
  const workflow = readFixture("valid/workflow-candidate.json") as Record<string, unknown>;
  const metric = readFixture("valid/metric.json") as Record<string, unknown>;
  const trace = readFixture("valid/trace.json") as Record<string, unknown>;
  const runId = run.run_id;

  return {
    contract_version: "1.0.0",
    fixture_version: "1.0.0",
    methodology_version: "1.0.0",
    dataset,
    run,
    split: { train: 70, validation: 15, test: 15 },
    categories: [
      {
        category_id: workflow.category_id,
        category_key: "product_how_to",
        display_name: "Product how-to",
        ticket_count: 100,
        split: { train: 70, validation: 15, test: 15 },
        treatment: "auto_resolution_candidate",
        mandatory_review: false,
        risk_flags: [],
        explanation: "Documentation-backed synthetic category.",
      },
    ],
    workflow_candidate: { ...workflow, run_id: runId },
    candidate_score: {
      evaluation_split: "test",
      evaluated_tickets: 1,
      evidence_coverage: 1,
      safe_decision_accuracy: 1,
      passed: true,
    },
    metrics: [{ ...metric, run_id: runId }],
    traces: [{ ...trace, run_id: runId }],
    disclosure: {
      orchestration_mode: "deterministic_in_process",
      model_calls: 0,
      contains_ticket_text: false,
      timing_kind: "deterministic_estimate",
      limitations: ["Synthetic fixture only."],
    },
  };
}

describe("sample evaluation report", () => {
  it("accepts a linked aggregate-only report", () => {
    expect(isSampleEvaluationReport(reportFixture())).toBe(true);
  });

  it("rejects cross-run metrics and unexpected response fields", () => {
    const crossRun = reportFixture();
    crossRun.metrics = [
      {
        ...(crossRun.metrics as Record<string, unknown>[])[0],
        run_id: "cc7aa769-48d4-4924-9201-0db7f77456b7",
      },
    ];
    const extraField = { ...reportFixture(), raw_ticket_text: "must not cross this boundary" };

    expect(isSampleEvaluationReport(crossRun)).toBe(false);
    expect(isSampleEvaluationReport(extraField)).toBe(false);
  });
});
