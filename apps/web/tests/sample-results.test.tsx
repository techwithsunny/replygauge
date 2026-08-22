import { readFileSync } from "node:fs";

import { isSampleEvaluationReport, type SampleEvaluationReport } from "@resolvelab/contracts";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  SampleEmptyState,
  SampleFailureState,
  SampleResults,
} from "../src/components/sample-results";
import { runSampleEvaluation } from "../src/lib/sample-evaluation";

const contractFixtureRoot = new URL("../../../fixtures/contracts/v1/valid/", import.meta.url);

function contractFixture(name: string): Record<string, unknown> {
  return JSON.parse(readFileSync(new URL(name, contractFixtureRoot), "utf8")) as Record<
    string,
    unknown
  >;
}

function sampleReport(): SampleEvaluationReport {
  const dataset = { ...contractFixture("dataset.json"), row_count: 300 };
  const run = contractFixture("run.json");
  const workflow = {
    ...contractFixture("workflow-candidate.json"),
    category_id: "0b1b8f31-5c49-5fda-b0c8-74d51bdebbf4",
    treatment: "auto_resolution_candidate",
    summary: "Prepare a documentation-backed answer with confidence gates.",
  };
  const baseMetric = contractFixture("metric.json");
  const baseTrace = contractFixture("trace.json");
  const categoryDefinitions = [
    [
      "15963aaf-e4b6-53d1-bb0b-d660c4c7dcad",
      "password_access_issue",
      "Password and access issues",
      72,
      11,
      "draft_reply",
      false,
      ["account_ownership", "identity"],
    ],
    [
      "a506adf2-68d2-5d3e-9f65-b9f8d7b91143",
      "invoice_question",
      "Invoice questions",
      54,
      8,
      "draft_reply",
      false,
      [],
    ],
    [
      "9cc81e5d-0a7e-54f2-b392-fba5159c3e2b",
      "integration_configuration",
      "Integration configuration",
      60,
      9,
      "enrichment",
      false,
      [],
    ],
    [
      "0b1b8f31-5c49-5fda-b0c8-74d51bdebbf4",
      "product_how_to",
      "Product how-to",
      48,
      7,
      "auto_resolution_candidate",
      false,
      [],
    ],
    [
      "19ac1859-8e2c-5f67-989d-2d327e41851c",
      "suspected_security_issue",
      "Suspected security issues",
      30,
      4,
      "human_only",
      true,
      ["security", "sensitive_data"],
    ],
    [
      "50d9c097-f2ce-5e1b-a7eb-4dcb76b2f3a3",
      "cancellation_refund_request",
      "Cancellation and refund requests",
      36,
      6,
      "human_only",
      true,
      ["refund", "billing_dispute"],
    ],
  ] as const;
  const categories = categoryDefinitions.map(
    ([id, key, name, count, test, treatment, mandatoryReview, risks]) => ({
      category_id: id,
      category_key: key,
      display_name: name,
      ticket_count: count,
      split: {
        train: count - test - Math.round(count * 0.15),
        validation: Math.round(count * 0.15),
        test,
      },
      treatment,
      mandatory_review: mandatoryReview,
      risk_flags: risks,
      explanation: `${name} uses a documented synthetic baseline treatment.`,
    }),
  );
  const metricDefinitions = [
    ["projected_deflection", 0.16, "ratio", "estimated", 300],
    ["human_review_rate", 0.84, "ratio", "estimated", 300],
    ["quality", 1, "score", "measured", 7],
    ["cost", 0, "usd", "measured", 0],
    ["latency", 33, "milliseconds", "heuristic", 0],
  ] as const;
  const activities = [
    "load_fixture",
    "validate_fixture",
    "assign_deterministic_split",
    "load_baseline_taxonomy",
    "score_workflow_candidate",
    "aggregate_baseline_metrics",
    "generate_report_data",
  ];
  const report: unknown = {
    contract_version: "1.0.0",
    fixture_version: "1.0.0",
    methodology_version: "1.0.0",
    dataset,
    run,
    split: { train: 210, validation: 45, test: 45 },
    categories,
    workflow_candidate: workflow,
    candidate_score: {
      evaluation_split: "test",
      evaluated_tickets: 7,
      evidence_coverage: 1,
      safe_decision_accuracy: 1,
      passed: true,
    },
    metrics: metricDefinitions.map(([name, value, unit, status, sampleSize], index) => ({
      ...baseMetric,
      metric_id: `7000000${index + 1}-7777-4777-8777-777777777777`,
      name,
      value,
      unit,
      status,
      sample_size: sampleSize,
      formula: `${name} fixture formula`,
    })),
    traces: activities.map((activityName, index) => ({
      ...baseTrace,
      trace_id: `8000000${index + 1}-8888-4888-8888-888888888888`,
      activity_id: `activity-${index + 1}`,
      activity_name: activityName,
      duration_ms: index + 1,
    })),
    disclosure: {
      orchestration_mode: "deterministic_in_process",
      model_calls: 0,
      contains_ticket_text: false,
      timing_kind: "deterministic_estimate",
      limitations: ["Synthetic fixture only.", "No model provider is called."],
    },
  };

  expect(isSampleEvaluationReport(report)).toBe(true);
  return report as SampleEvaluationReport;
}

describe("sample results dashboard", () => {
  it("shows qualified metrics, policy boundaries, and the aggregate trace", () => {
    const html = renderToStaticMarkup(<SampleResults report={sampleReport()} />);

    expect(html).toContain("A cautious 16% of sample tickets");
    expect(html).toContain("Human review");
    expect(html).toContain("84%");
    expect(html).toContain("Held-out quality");
    expect(html).toContain("Sample size");
    expect(html).toContain("Show methodology");
    expect(html).toContain("Suspected security issues");
    expect(html).toContain("Cancellation and refund requests");
    expect(html.match(/Mandatory human review/g)?.length).toBe(2);
    expect(html).toContain("Load Fixture");
    expect(html).toContain("7 deterministic steps · no ticket text");
    expect(html).toContain("The built-in sample was loaded for you");
    expect(html).toContain("There was no upload step");
    expect(html).toContain('href="/workspace/new"');
    expect(html).toContain('href="/sample-data/replygauge-synthetic-tickets.csv"');
    expect(html).toContain("Optional implementation files");
    expect(html).toContain("outputs from the completed analysis");
    expect(html).toContain("Open optional technical exports");
    expect(html).toContain("No source code is exposed here");
    expect(html).not.toContain("Artifact preview");
    expect(html).not.toContain("raw_ticket_text");
  });

  it("guides the public demo through discovery, rejection, and measurement", () => {
    const html = renderToStaticMarkup(<SampleResults report={sampleReport()} />);
    const repetition = html.indexOf("Moment one: Repetition becomes visible.");
    const rejection = html.indexOf("Moment two: Volume is not permission.");
    const measurement = html.indexOf("Moment three: A safe candidate earns a bounded pilot.");

    expect(html).toContain("See the decision in three moments.");
    expect(html).toContain('href="#moment-repetition"');
    expect(html).toContain('href="#moment-rejection"');
    expect(html).toContain('href="#moment-measurement"');
    expect(repetition).toBeGreaterThan(-1);
    expect(rejection).toBeGreaterThan(repetition);
    expect(measurement).toBeGreaterThan(rejection);
    expect(html).toContain("Auto-resolution rejected");
    expect(html).toContain("Password and access issues");
    expect(html).toContain("72 recurring tickets");
    expect(html).toContain("11 test tickets");
    expect(html).toContain("Account Ownership · Identity");
    expect(html).toContain("Product how-to earned the candidate lane.");
    expect(html).toContain("48 tickets");
    expect(html).toContain("7 tickets");
    expect(html).toContain("Bounded pilot candidate");
  });

  it("shows missing evidence as a partial report, never as a zero", () => {
    const report = sampleReport();
    const partial = {
      ...report,
      metrics: report.metrics.filter((metric) => metric.name !== "latency"),
    };
    const html = renderToStaticMarkup(<SampleResults report={partial} />);

    expect(html).toContain("Partial report");
    expect(html).toContain("Available values remain labelled");
    expect(html).toContain("Unavailable");
  });

  it("treats an explicitly unavailable decision metric as partial", () => {
    const report = sampleReport();
    const partial = {
      ...report,
      metrics: report.metrics.map((metric) =>
        metric.name === "projected_deflection"
          ? { ...metric, status: "unavailable" as const, value: null }
          : metric,
      ),
    };
    const html = renderToStaticMarkup(<SampleResults report={partial} />);

    expect(html).toContain("Partial report");
    expect(html).toContain("needs more evidence before it can estimate deflection");
    expect(html).not.toContain("A cautious Unavailable");
  });

  it("reports evidence coverage and safe-decision accuracy independently", () => {
    const report = sampleReport();
    const differingScores = {
      ...report,
      candidate_score: {
        ...report.candidate_score,
        evidence_coverage: 0.86,
        safe_decision_accuracy: 0.71,
      },
    };
    const html = renderToStaticMarkup(<SampleResults report={differingScores} />);

    expect(html).toContain("evidence coverage was 86%");
    expect(html).toContain("safe-decision accuracy was 71%");
  });

  it("provides truthful empty and failed states", () => {
    const empty = renderToStaticMarkup(<SampleEmptyState />);
    const failed = renderToStaticMarkup(<SampleFailureState message="Stable failure message." />);

    expect(empty).toContain("nothing to upload");
    expect(empty).toContain("Upload a synthetic CSV instead");
    expect(empty).toContain('href="/sample?autostart=1"');
    expect(failed).toContain('role="alert"');
    expect(failed).toContain("Stable failure message");
    expect(failed).toContain("Retry sample");
  });
});

describe("sample evaluation API boundary", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("accepts a validated aggregate report", async () => {
    const fetchMock = vi.fn(() =>
      Promise.resolve(
        new Response(JSON.stringify(sampleReport()), {
          headers: { "content-type": "application/json" },
          status: 200,
        }),
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    const result = await runSampleEvaluation();

    expect(result.status).toBe("complete");
    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:8000/api/v1/sample/runs",
      expect.objectContaining({ body: "{}", cache: "no-store", method: "POST" }),
    );
  });

  it("fails closed when the response shape is not safe", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() =>
        Promise.resolve(
          new Response(JSON.stringify({ ...sampleReport(), raw_ticket_text: "blocked" }), {
            status: 200,
          }),
        ),
      ),
    );

    const result = await runSampleEvaluation();

    expect(result).toEqual({
      status: "failed",
      message: "The evaluator returned a report ReplyGauge could not safely validate.",
    });
  });

  it.each([
    [429, "The public sample has reached a safety limit. Wait, then retry."],
    [503, "The public sample is temporarily paused. Try again later."],
  ])("presents a recoverable message for an admission response", async (status, message) => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => Promise.resolve(new Response(null, { status }))),
    );

    const result = await runSampleEvaluation();

    expect(result).toEqual({ status: "failed", message });
  });
});
