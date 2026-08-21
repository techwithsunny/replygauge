"use client";

import { useMemo, useState } from "react";

import { trackLaunchEvent } from "../lib/launch-events";

type MetricStatus = "measured" | "estimated" | "heuristic" | "directional" | "unavailable";

const EXAMPLES_PER_PAGE = 12;

interface MetricValue {
  readonly label: string;
  readonly value: number | null;
  readonly unit: "ratio" | "usd" | "milliseconds";
  readonly status: MetricStatus;
  readonly sample_size: number;
  readonly formula: string;
}

interface PerformanceSnapshot {
  readonly label: "baseline" | "candidate";
  readonly threshold: number | null;
  readonly selected_tickets: number;
  readonly projected_auto_resolved_tickets: number;
  readonly automation_coverage: MetricValue;
  readonly quality: MetricValue;
  readonly projected_deflection: MetricValue;
  readonly human_review_rate: MetricValue;
  readonly cost_per_evaluated_ticket: MetricValue;
  readonly cost_per_projected_resolved_ticket: MetricValue;
  readonly per_ticket_p50_latency: MetricValue;
  readonly per_ticket_p95_latency: MetricValue;
}

interface ThresholdSweepPoint {
  readonly threshold: number;
  readonly selected_tickets: number;
  readonly projected_auto_resolved_tickets: number;
  readonly automation_coverage: number;
  readonly quality: number | null;
  readonly projected_deflection: number;
  readonly human_review_rate: number;
  readonly status: MetricStatus;
}

export interface HeldOutEvaluationReport {
  readonly evaluation_id: string;
  readonly dataset_id: string;
  readonly generation_id: string;
  readonly evaluator_version: string;
  readonly evaluated_tickets: number;
  readonly configuration: {
    readonly dataset_hash: string;
    readonly split_seed: number;
    readonly taxonomy_pipeline_version: string;
    readonly workflow_generator_version: string;
    readonly decision_policy_version: string;
    readonly judge_configuration_id: string;
    readonly confidence_threshold: number;
    readonly evidence_threshold: number;
    readonly threshold_sweep: readonly number[];
  };
  readonly routing: {
    readonly status: MetricStatus;
    readonly labelled_tickets: number;
    readonly accuracy: MetricValue;
    readonly macro_f1: MetricValue;
    readonly per_class: readonly {
      readonly label: string;
      readonly precision: number;
      readonly recall: number;
      readonly f1: number;
      readonly support: number;
    }[];
    readonly confusion: readonly {
      readonly actual: string;
      readonly predicted: string;
      readonly count: number;
    }[];
  };
  readonly reply: {
    readonly status: MetricStatus;
    readonly referenced_drafts: number;
    readonly evidence_coverage: MetricValue;
    readonly unsupported_claim_rate: MetricValue;
    readonly task_completion_score: MetricValue;
    readonly semantic_similarity: MetricValue;
    readonly judge_score: MetricValue;
    readonly abstention_rate: MetricValue;
    readonly human_review_rate: MetricValue;
    readonly judge_configuration_id: string;
    readonly warning: string | null;
  };
  readonly baseline: PerformanceSnapshot;
  readonly candidate: PerformanceSnapshot;
  readonly threshold_sweep: readonly ThresholdSweepPoint[];
  readonly examples: readonly {
    readonly ticket_id: string;
    readonly category_id: string;
    readonly actual_label: string | null;
    readonly predicted_label: string;
    readonly decision: "draft_ready" | "needs_human_review" | "insufficient_evidence";
    readonly confidence_rubric_score: number;
    readonly selected_at_threshold: boolean;
    readonly passed_reply_rules: boolean | null;
    readonly reasons: readonly string[];
  }[];
  readonly limitations: readonly string[];
  readonly methodology_note: string;
}

export function EvaluationDashboard({
  datasetId,
  generationId,
}: {
  readonly datasetId: string;
  readonly generationId: string;
}) {
  const [report, setReport] = useState<HeldOutEvaluationReport | null>(null);
  const [isEvaluating, setIsEvaluating] = useState(false);
  const [error, setError] = useState("");

  async function runEvaluation() {
    setError("");
    setIsEvaluating(true);
    try {
      const response = await fetch(`/api/private/datasets/${datasetId}/held-out-evaluations`, {
        body: JSON.stringify({ generation_id: generationId }),
        headers: { "content-type": "application/json" },
        method: "POST",
      });
      const payload: unknown = await response.json();
      if (!response.ok || !isHeldOutEvaluationReport(payload)) {
        const detail =
          isRecord(payload) && typeof payload.detail === "string"
            ? payload.detail
            : "The held-out evaluation could not complete.";
        throw new Error(detail);
      }
      setReport(payload);
      void trackLaunchEvent("run_completed");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The evaluation could not complete.");
      void trackLaunchEvent("run_failed");
    } finally {
      setIsEvaluating(false);
    }
  }

  if (!report) {
    return (
      <section className="evaluation-launch" aria-labelledby="evaluation-launch-title">
        <div>
          <span className="data-label">Held-out evaluation</span>
          <h2 id="evaluation-launch-title">Measure the workflow on unseen tickets</h2>
          <p>
            Run the recorded candidate against the test split. ResolveLab will expose the formulas,
            sample sizes, unavailable metrics, and quality-versus-coverage trade-off.
          </p>
          {error ? <p className="evaluation-error">{error}</p> : null}
        </div>
        <button
          className="button button-primary"
          disabled={isEvaluating}
          onClick={() => void runEvaluation()}
          type="button"
        >
          {isEvaluating ? "Evaluating test split…" : "Run held-out evaluation"}
        </button>
      </section>
    );
  }

  return <EvaluationReportPanel report={report} />;
}

export function EvaluationReportPanel({ report }: { readonly report: HeldOutEvaluationReport }) {
  const initialIndex = Math.max(
    0,
    report.threshold_sweep.findIndex(
      (point) => point.threshold === report.configuration.confidence_threshold,
    ),
  );
  const [thresholdIndex, setThresholdIndex] = useState(initialIndex);
  const [examplePage, setExamplePage] = useState(0);
  const point = report.threshold_sweep[thresholdIndex] ?? report.threshold_sweep[0];
  const confusionLabels = useMemo(
    () =>
      Array.from(
        new Set(report.routing.confusion.flatMap((cell) => [cell.actual, cell.predicted])),
      ).sort(),
    [report.routing.confusion],
  );
  const examplePageCount = Math.max(1, Math.ceil(report.examples.length / EXAMPLES_PER_PAGE));
  const visibleExamplePage = Math.min(examplePage, examplePageCount - 1);
  const exampleStart = visibleExamplePage * EXAMPLES_PER_PAGE;
  const visibleExamples = report.examples.slice(exampleStart, exampleStart + EXAMPLES_PER_PAGE);
  const visibleExampleEnd = exampleStart + visibleExamples.length;

  if (!point) return null;
  return (
    <section className="evaluation-report" aria-labelledby="evaluation-report-title">
      <header className="evaluation-report-heading">
        <div>
          <span className="data-label">Evaluation ledger · test split only</span>
          <h2 id="evaluation-report-title">Candidate evidence under load</h2>
          <p>{report.methodology_note}</p>
        </div>
        <dl>
          <div>
            <dt>Held-out tickets</dt>
            <dd>{report.evaluated_tickets}</dd>
          </div>
          <div>
            <dt>Evaluator</dt>
            <dd>{report.evaluator_version}</dd>
          </div>
        </dl>
      </header>

      <section className="evaluation-summary" aria-labelledby="evaluation-summary-title">
        <div className="evaluation-section-heading">
          <div>
            <span className="data-label">Baseline versus candidate</span>
            <h3 id="evaluation-summary-title">What the selected threshold changes</h3>
          </div>
          <StatusBadge status={point.status} />
        </div>
        <div className="comparison-ledger">
          <SnapshotCard snapshot={report.baseline} />
          <div className="snapshot-card snapshot-card-candidate">
            <span>Candidate · {formatPercent(point.threshold)} threshold</span>
            <strong>{formatPercent(point.projected_deflection)}</strong>
            <small>Projected deflection</small>
            <dl>
              <div>
                <dt>Coverage</dt>
                <dd>{formatPercent(point.automation_coverage)}</dd>
              </div>
              <div>
                <dt>Quality</dt>
                <dd>{point.quality === null ? "Unavailable" : formatPercent(point.quality)}</dd>
              </div>
              <div>
                <dt>Human review</dt>
                <dd>{formatPercent(point.human_review_rate)}</dd>
              </div>
              <div>
                <dt>Projected resolved</dt>
                <dd>{point.projected_auto_resolved_tickets}</dd>
              </div>
            </dl>
          </div>
        </div>
      </section>

      <section className="threshold-lab" aria-labelledby="threshold-lab-title">
        <div className="evaluation-section-heading">
          <div>
            <span className="data-label">Threshold lab · no new model calls</span>
            <h3 id="threshold-lab-title">Quality versus coverage</h3>
          </div>
          <output htmlFor="confidence-threshold">{formatPercent(point.threshold)}</output>
        </div>
        <label htmlFor="confidence-threshold">
          Confidence rubric threshold
          <input
            aria-valuetext={`${formatPercent(point.threshold)} confidence threshold`}
            id="confidence-threshold"
            max={report.threshold_sweep.length - 1}
            min="0"
            onChange={(event) => setThresholdIndex(Number(event.target.value))}
            step="1"
            type="range"
            value={thresholdIndex}
          />
        </label>
        <QualityCoverageChart points={report.threshold_sweep} selectedIndex={thresholdIndex} />
        <p className="threshold-disclosure">
          Coverage is the share selected for automation. Projected deflection counts only selected
          tickets that also pass the reply rules. Neither is observed production deflection.
        </p>
      </section>

      <section className="metric-ledger" aria-labelledby="reply-metrics-title">
        <div className="evaluation-section-heading">
          <div>
            <span className="data-label">Reply rules</span>
            <h3 id="reply-metrics-title">Evidence, completion, and abstention</h3>
          </div>
          <StatusBadge status={report.reply.status} />
        </div>
        <div className="metric-ledger-grid">
          {[
            report.reply.evidence_coverage,
            report.reply.unsupported_claim_rate,
            report.reply.task_completion_score,
            report.reply.abstention_rate,
            report.reply.human_review_rate,
          ].map((metric) => (
            <MetricCard key={metric.label} metric={metric} />
          ))}
        </div>
        {report.reply.warning ? <p className="judge-warning">{report.reply.warning}</p> : null}
      </section>

      <section className="confusion-view" aria-labelledby="confusion-title">
        <div className="evaluation-section-heading">
          <div>
            <span className="data-label">Routing quality</span>
            <h3 id="confusion-title">Confusion view</h3>
          </div>
          <StatusBadge status={report.routing.status} />
        </div>
        {report.routing.confusion.length ? (
          <>
            <div className="routing-score-strip">
              <MetricCard metric={report.routing.accuracy} />
              <MetricCard metric={report.routing.macro_f1} />
            </div>
            <div
              aria-label="Routing confusion matrix; scroll horizontally for more columns"
              className="confusion-table-wrap"
              role="region"
              tabIndex={0}
            >
              <table>
                <caption>
                  Rows are historical labels; columns are predicted routes.{" "}
                  {report.routing.labelled_tickets} labelled tickets.
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Actual \ Predicted</th>
                    {confusionLabels.map((label) => (
                      <th key={label} scope="col">
                        {humanize(label)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {confusionLabels.map((actual) => (
                    <tr key={actual}>
                      <th scope="row">{humanize(actual)}</th>
                      {confusionLabels.map((predicted) => {
                        const count =
                          report.routing.confusion.find(
                            (cell) => cell.actual === actual && cell.predicted === predicted,
                          )?.count ?? 0;
                        return (
                          <td
                            className={actual === predicted ? "confusion-match" : ""}
                            key={predicted}
                          >
                            {count}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <ul className="per-class-cards">
              {report.routing.per_class.map((item) => (
                <li key={item.label}>
                  <strong>{humanize(item.label)}</strong>
                  <span>Precision {formatPercent(item.precision)}</span>
                  <span>Recall {formatPercent(item.recall)}</span>
                  <span>F1 {formatPercent(item.f1)}</span>
                  <small>{item.support} held-out tickets</small>
                </li>
              ))}
            </ul>
          </>
        ) : (
          <UnavailableState text="Historical category labels are unavailable, so routing metrics cannot be measured." />
        )}
      </section>

      <section className="evaluation-economics" aria-labelledby="economics-title">
        <div className="evaluation-section-heading">
          <div>
            <span className="data-label">Cost and latency</span>
            <h3 id="economics-title">Recorded candidate economics</h3>
          </div>
          <StatusBadge status="estimated" />
        </div>
        <div className="metric-ledger-grid economics-grid">
          <MetricCard metric={report.candidate.cost_per_evaluated_ticket} />
          <MetricCard metric={report.candidate.cost_per_projected_resolved_ticket} />
          <MetricCard metric={report.candidate.per_ticket_p50_latency} />
          <MetricCard metric={report.candidate.per_ticket_p95_latency} />
        </div>
      </section>

      <section className="example-review" aria-labelledby="examples-title">
        <div className="evaluation-section-heading">
          <div>
            <span className="data-label">Case review · identifiers only</span>
            <h3 id="examples-title">Why each held-out ticket routed this way</h3>
          </div>
        </div>
        <div
          aria-label="Held-out ticket review; scroll horizontally for more columns"
          className="example-table-wrap"
          role="region"
          tabIndex={0}
        >
          <table>
            <thead>
              <tr>
                <th scope="col">Ticket</th>
                <th scope="col">Actual / predicted</th>
                <th scope="col">Decision</th>
                <th scope="col">Rubric</th>
                <th scope="col">Reply rules</th>
              </tr>
            </thead>
            <tbody>
              {visibleExamples.map((example) => (
                <tr key={example.ticket_id}>
                  <th scope="row">
                    <code>{shortId(example.ticket_id)}</code>
                  </th>
                  <td>
                    {humanize(example.actual_label ?? "unlabelled")} /{" "}
                    {humanize(example.predicted_label)}
                  </td>
                  <td>{humanize(example.decision)}</td>
                  <td>{formatPercent(example.confidence_rubric_score)}</td>
                  <td>{formatPass(example.passed_reply_rules)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <ul className="example-cards">
          {visibleExamples.map((example) => (
            <li key={example.ticket_id}>
              <code>{shortId(example.ticket_id)}</code>
              <strong>{humanize(example.decision)}</strong>
              <span>
                {humanize(example.actual_label ?? "unlabelled")} →{" "}
                {humanize(example.predicted_label)}
              </span>
              <small>
                Rubric {formatPercent(example.confidence_rubric_score)} ·{" "}
                {formatPass(example.passed_reply_rules)}
              </small>
            </li>
          ))}
        </ul>
        {examplePageCount > 1 ? (
          <nav className="example-pagination" aria-label="Held-out ticket pages">
            <p aria-live="polite">
              Showing {exampleStart + 1}–{visibleExampleEnd} of {report.examples.length} evaluated
              tickets.
            </p>
            <div>
              <button
                className="text-button"
                disabled={visibleExamplePage === 0}
                onClick={() => setExamplePage((page) => Math.max(0, page - 1))}
                type="button"
              >
                Previous cases
              </button>
              <span aria-current="page">
                Page {visibleExamplePage + 1} of {examplePageCount}
              </span>
              <button
                className="text-button"
                disabled={visibleExamplePage === examplePageCount - 1}
                onClick={() => setExamplePage((page) => Math.min(examplePageCount - 1, page + 1))}
                type="button"
              >
                Next cases
              </button>
            </div>
          </nav>
        ) : null}
      </section>

      <aside className="evaluation-limitations" aria-labelledby="limitations-title">
        <span className="data-label">Read before deciding</span>
        <h3 id="limitations-title">Limitations and interpretation</h3>
        <ul>
          {report.limitations.map((limitation) => (
            <li key={limitation}>{limitation}</li>
          ))}
        </ul>
      </aside>

      <footer className="evaluation-configuration">
        Dataset <code>{report.configuration.dataset_hash.slice(0, 12)}…</code> · Split seed{" "}
        <code>{report.configuration.split_seed}</code> · Decision policy{" "}
        <code>{report.configuration.decision_policy_version}</code> · Judge{" "}
        <code>{report.configuration.judge_configuration_id}</code>
      </footer>
    </section>
  );
}

function SnapshotCard({ snapshot }: { readonly snapshot: PerformanceSnapshot }) {
  return (
    <div className="snapshot-card">
      <span>No-automation baseline</span>
      <strong>{formatMetric(snapshot.projected_deflection)}</strong>
      <small>Projected deflection</small>
      <dl>
        <div>
          <dt>Coverage</dt>
          <dd>{formatMetric(snapshot.automation_coverage)}</dd>
        </div>
        <div>
          <dt>Quality</dt>
          <dd>{formatMetric(snapshot.quality)}</dd>
        </div>
        <div>
          <dt>Human review</dt>
          <dd>{formatMetric(snapshot.human_review_rate)}</dd>
        </div>
        <div>
          <dt>Projected resolved</dt>
          <dd>{snapshot.projected_auto_resolved_tickets}</dd>
        </div>
      </dl>
    </div>
  );
}

function MetricCard({ metric }: { readonly metric: MetricValue }) {
  return (
    <article className="evaluation-metric-card">
      <span>{metric.label}</span>
      <strong>{formatMetric(metric)}</strong>
      <small>
        {metric.status} · n={metric.sample_size}
      </small>
      <p>{metric.formula}</p>
    </article>
  );
}

function StatusBadge({ status }: { readonly status: MetricStatus }) {
  return <span className={`metric-status metric-status-${status}`}>{status}</span>;
}

function QualityCoverageChart({
  points,
  selectedIndex,
}: {
  readonly points: readonly ThresholdSweepPoint[];
  readonly selectedIndex: number;
}) {
  const coordinates = points.flatMap((point, index) =>
    point.quality === null
      ? []
      : [
          {
            index,
            threshold: point.threshold,
            x: 26 + point.automation_coverage * 244,
            y: 20 + (1 - point.quality) * 130,
          },
        ],
  );
  if (!coordinates.length) {
    return (
      <UnavailableState text="Quality-versus-coverage cannot be plotted until a selected draft has a held-out reference result." />
    );
  }
  const path = coordinates
    .map((point, index) => `${index ? "L" : "M"}${point.x},${point.y}`)
    .join(" ");
  return (
    <figure className="quality-coverage-chart">
      <svg
        aria-labelledby="quality-chart-title quality-chart-description"
        role="img"
        viewBox="0 0 300 180"
      >
        <title id="quality-chart-title">Quality versus automation coverage by threshold</title>
        <desc id="quality-chart-description">
          Each point is a recorded threshold sweep with an available quality result. Unavailable
          quality is omitted rather than plotted as zero.
        </desc>
        <path className="chart-axis" d="M26 20V150H270" />
        <path className="chart-series" d={path} />
        {coordinates.map((coordinate) => (
          <circle
            className={
              coordinate.index === selectedIndex
                ? "chart-point chart-point-selected"
                : "chart-point"
            }
            cx={coordinate.x}
            cy={coordinate.y}
            key={coordinate.threshold}
            r={coordinate.index === selectedIndex ? 5 : 3}
          />
        ))}
        <text x="26" y="170">
          0% coverage
        </text>
        <text textAnchor="end" x="270" y="170">
          100% coverage
        </text>
        <text x="30" y="16">
          100% quality
        </text>
      </svg>
      <figcaption>
        Selected: {formatPercent(points[selectedIndex]?.automation_coverage ?? 0)} coverage ·{" "}
        {points[selectedIndex]?.quality === null
          ? "quality unavailable"
          : `${formatPercent(points[selectedIndex]?.quality ?? 0)} quality`}
        .
      </figcaption>
    </figure>
  );
}

function UnavailableState({ text }: { readonly text: string }) {
  return (
    <p className="evaluation-unavailable">
      <strong>Unavailable</strong>
      {text}
    </p>
  );
}

function formatMetric(metric: MetricValue): string {
  if (metric.value === null) return "Unavailable";
  if (metric.unit === "ratio") return formatPercent(metric.value);
  if (metric.unit === "usd") return `$${metric.value.toFixed(4)}`;
  return `${Math.round(metric.value)} ms`;
}

function formatPercent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

function formatPass(value: boolean | null): string {
  if (value === null) return "Not evaluated";
  return value ? "Passed" : "Did not pass";
}

function shortId(value: string): string {
  return `${value.slice(0, 8)}…`;
}

function humanize(value: string): string {
  return value.replaceAll("_", " ").replace(/\b\w/g, (character) => character.toUpperCase());
}

function isHeldOutEvaluationReport(value: unknown): value is HeldOutEvaluationReport {
  return (
    isRecord(value) &&
    typeof value.evaluation_id === "string" &&
    typeof value.dataset_id === "string" &&
    typeof value.generation_id === "string" &&
    typeof value.evaluated_tickets === "number" &&
    isRecord(value.configuration) &&
    isRecord(value.routing) &&
    isRecord(value.reply) &&
    isRecord(value.baseline) &&
    isRecord(value.candidate) &&
    Array.isArray(value.threshold_sweep) &&
    value.threshold_sweep.length > 0 &&
    Array.isArray(value.examples) &&
    Array.isArray(value.limitations) &&
    typeof value.methodology_note === "string"
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}
