import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import {
  EvaluationReportPanel,
  type HeldOutEvaluationReport,
} from "../src/components/evaluation-dashboard";

function metric(
  label: string,
  value: number | null,
  status: "directional" | "estimated" | "unavailable" = "directional",
  unit: "ratio" | "usd" | "milliseconds" = "ratio",
) {
  return {
    formula: `${label.toLowerCase()} published formula`,
    label,
    sample_size: value === null ? 0 : 8,
    status,
    unit,
    value,
  } as const;
}

const report: HeldOutEvaluationReport = {
  baseline: {
    automation_coverage: metric("Automation coverage", 0),
    cost_per_evaluated_ticket: metric("Cost per evaluated", 0, "estimated", "usd"),
    cost_per_projected_resolved_ticket: metric(
      "Cost per projected resolved",
      null,
      "unavailable",
      "usd",
    ),
    human_review_rate: metric("Human review", 1),
    label: "baseline",
    per_ticket_p50_latency: metric("p50 latency", 0, "estimated", "milliseconds"),
    per_ticket_p95_latency: metric("p95 latency", 0, "estimated", "milliseconds"),
    projected_auto_resolved_tickets: 0,
    projected_deflection: metric("Projected deflection", 0),
    quality: metric("Quality", null, "unavailable"),
    selected_tickets: 0,
    threshold: null,
  },
  candidate: {
    automation_coverage: metric("Automation coverage", 0.25),
    cost_per_evaluated_ticket: metric("Cost per evaluated", 0, "estimated", "usd"),
    cost_per_projected_resolved_ticket: metric(
      "Cost per projected resolved",
      null,
      "unavailable",
      "usd",
    ),
    human_review_rate: metric("Human review", 0.75),
    label: "candidate",
    per_ticket_p50_latency: metric("p50 latency", 5, "estimated", "milliseconds"),
    per_ticket_p95_latency: metric("p95 latency", 8, "estimated", "milliseconds"),
    projected_auto_resolved_tickets: 0,
    projected_deflection: metric("Projected deflection", 0),
    quality: metric("Quality", null, "unavailable"),
    selected_tickets: 2,
    threshold: 0.85,
  },
  configuration: {
    confidence_threshold: 0.85,
    dataset_hash: "a".repeat(64),
    decision_policy_version: "1.0.0",
    evidence_threshold: 0.8,
    judge_configuration_id: "deterministic-rule-judge-v1",
    split_seed: 20_260_817,
    taxonomy_pipeline_version: "category-pipeline-v1",
    threshold_sweep: [0.8, 0.85, 0.9],
    workflow_generator_version: "1.0.0",
  },
  dataset_id: "10000000-0000-4000-8000-000000000001",
  evaluated_tickets: 8,
  evaluation_id: "20000000-0000-4000-8000-000000000002",
  evaluator_version: "held-out-evaluator-v1",
  examples: [
    {
      actual_label: "product_how_to",
      category_id: "30000000-0000-4000-8000-000000000003",
      confidence_rubric_score: 0,
      decision: "insufficient_evidence",
      passed_reply_rules: null,
      predicted_label: "product_how_to",
      reasons: ["No persisted held-out draft decision was available."],
      selected_at_threshold: false,
      ticket_id: "40000000-0000-4000-8000-000000000004",
    },
  ],
  generation_id: "50000000-0000-4000-8000-000000000005",
  limitations: [
    "Projected deflection is not observed production deflection.",
    "Reply-quality metrics are unavailable because no referenced drafts exist.",
  ],
  methodology_note: "Projected deflection is not actual deflection.",
  reply: {
    abstention_rate: metric("Abstention rate", 1),
    evidence_coverage: metric("Evidence coverage", null, "unavailable"),
    human_review_rate: metric("Human-review rate", 1),
    judge_configuration_id: "deterministic-rule-judge-v1",
    judge_score: metric("Independent judge score", null, "unavailable"),
    referenced_drafts: 0,
    semantic_similarity: metric("Resolution similarity", null, "unavailable"),
    status: "unavailable",
    task_completion_score: metric("Task-completion score", null, "unavailable"),
    unsupported_claim_rate: metric("Unsupported-claim rate", null, "unavailable"),
    warning: null,
  },
  routing: {
    accuracy: metric("Routing accuracy", 0.75),
    confusion: [
      { actual: "product_how_to", count: 6, predicted: "product_how_to" },
      { actual: "product_how_to", count: 2, predicted: "billing" },
      { actual: "billing", count: 0, predicted: "product_how_to" },
      { actual: "billing", count: 0, predicted: "billing" },
    ],
    labelled_tickets: 8,
    macro_f1: metric("Routing macro F1", 0.43),
    per_class: [{ f1: 0.86, label: "product_how_to", precision: 1, recall: 0.75, support: 8 }],
    status: "directional",
  },
  threshold_sweep: [
    {
      automation_coverage: 0.25,
      human_review_rate: 0.75,
      projected_auto_resolved_tickets: 0,
      projected_deflection: 0,
      quality: null,
      selected_tickets: 2,
      status: "directional",
      threshold: 0.8,
    },
    {
      automation_coverage: 0,
      human_review_rate: 1,
      projected_auto_resolved_tickets: 0,
      projected_deflection: 0,
      quality: null,
      selected_tickets: 0,
      status: "directional",
      threshold: 0.85,
    },
    {
      automation_coverage: 0,
      human_review_rate: 1,
      projected_auto_resolved_tickets: 0,
      projected_deflection: 0,
      quality: null,
      selected_tickets: 0,
      status: "directional",
      threshold: 0.9,
    },
  ],
};

describe("evaluation report", () => {
  it("shows trade-offs, unavailable states, formulas, and limitations without ticket text", () => {
    const html = renderToStaticMarkup(<EvaluationReportPanel report={report} />);

    expect(html).toContain("Baseline versus candidate");
    expect(html).toContain("Quality versus coverage");
    expect(html).toContain("Confusion view");
    expect(html).toContain("Cost and latency");
    expect(html).toContain("Limitations and interpretation");
    expect(html).toContain("Unavailable");
    expect(html).toContain("not actual deflection");
    expect(html).toContain("published formula");
    expect(html).toContain("40000000…");
    expect(html).not.toContain("synthetic customer said");
  });

  it("paginates large held-out case collections instead of rendering an unbounded table", () => {
    const example = report.examples[0]!;
    const pagedReport: HeldOutEvaluationReport = {
      ...report,
      examples: Array.from({ length: 13 }, (_, index) => ({
        ...example,
        ticket_id: `${index.toString().padStart(8, "0")}-0000-4000-8000-000000000004`,
      })),
    };

    const html = renderToStaticMarkup(<EvaluationReportPanel report={pagedReport} />);

    expect(html).toContain("Showing 1–12 of 13 evaluated tickets.");
    expect(html).toContain("Page 1 of 2");
    expect(html).toContain("Previous cases");
    expect(html).toContain("Next cases");
    expect(html).not.toContain("00000012…");
  });
});
