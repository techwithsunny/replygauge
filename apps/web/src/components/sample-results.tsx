import type {
  CategorySummary,
  MetricContract,
  SampleEvaluationReport,
  TraceContract,
  WorkflowTreatment,
} from "@resolvelab/contracts";
import Link from "next/link";

import { ArrowIcon } from "./arrow-icon";
import { FailureLab } from "./failure-lab";
import { ExportWorkbench } from "./export-workbench";
import { UsefulnessRatingPanel } from "./usefulness-rating";

const expectedMetricNames = [
  "projected_deflection",
  "human_review_rate",
  "quality",
  "cost",
  "latency",
] as const;

const metricPresentation: Record<
  (typeof expectedMetricNames)[number],
  { readonly label: string; readonly context: string }
> = {
  projected_deflection: {
    label: "Projected deflection",
    context: "Share of all sample tickets covered by the held-out candidate result.",
  },
  human_review_rate: {
    label: "Human review",
    context: "Share kept with people under this one-candidate baseline.",
  },
  quality: {
    label: "Held-out quality",
    context: "Candidate test tickets meeting evidence and historical resolution checks.",
  },
  cost: {
    label: "Model cost",
    context: "Provider charges recorded by this evaluation.",
  },
  latency: {
    label: "Local latency",
    context: "Deterministic activity estimate, excluding network and provider time.",
  },
};

const statusDescriptions: Record<string, string> = {
  measured: "Calculated directly from this synthetic evaluation.",
  estimated: "Projected from the synthetic baseline and stated assumptions.",
  heuristic: "A directional value from a documented baseline rule.",
  unavailable: "The current evidence is not sufficient to calculate this value.",
};

const treatmentLabels: Record<WorkflowTreatment, string> = {
  routing: "Routing",
  enrichment: "Enrichment",
  draft_reply: "Draft reply",
  auto_resolution_candidate: "Candidate",
  human_only: "Human only",
};

function metricByName(report: SampleEvaluationReport, name: string): MetricContract | undefined {
  return report.metrics.find((metric) => metric.name === name);
}

function formatMetric(metric: MetricContract | undefined): string {
  if (!metric || metric.value === null) {
    return "Unavailable";
  }
  if (metric.unit === "ratio" || metric.unit === "score") {
    return `${Math.round(metric.value * 100)}%`;
  }
  if (metric.unit === "usd") {
    return new Intl.NumberFormat("en-US", { currency: "USD", style: "currency" }).format(
      metric.value,
    );
  }
  if (metric.unit === "milliseconds") {
    return `${Math.round(metric.value)} ms`;
  }
  return new Intl.NumberFormat("en-US").format(metric.value);
}

function humanize(value: string): string {
  return value
    .split("_")
    .map((part) => `${part.charAt(0).toUpperCase()}${part.slice(1)}`)
    .join(" ");
}

function MetricCard({ metric, name }: { metric: MetricContract | undefined; name: string }) {
  const presentation = metricPresentation[name as keyof typeof metricPresentation];
  const status = metric?.status ?? "unavailable";

  return (
    <article className="metric-card">
      <div className="metric-card-heading">
        <h3>{presentation?.label ?? humanize(name)}</h3>
        <span
          className={`metric-status metric-status-${status}`}
          title={statusDescriptions[status]}
        >
          {humanize(status)}
        </span>
      </div>
      <strong className="metric-value">{formatMetric(metric)}</strong>
      <p>{presentation?.context}</p>
      <dl className="metric-detail">
        <div>
          <dt>Sample size</dt>
          <dd>{metric?.sample_size ?? 0}</dd>
        </div>
        <div>
          <dt>Definition</dt>
          <dd>{metric?.definition_version ?? "Not available"}</dd>
        </div>
      </dl>
      <details className="method-tooltip">
        <summary>Show methodology</summary>
        <p>
          <strong>{humanize(status)}:</strong> {statusDescriptions[status]}
        </p>
        <p>{metric?.formula ?? "This metric could not be calculated from the available data."}</p>
      </details>
    </article>
  );
}

function CategoryTable({ categories }: { categories: readonly CategorySummary[] }) {
  const largestVolume = Math.max(...categories.map((category) => category.ticket_count));

  return (
    <div className="category-table-wrap">
      <table className="category-table">
        <caption>
          Category volume and baseline treatment across the 300-ticket synthetic fixture
        </caption>
        <thead>
          <tr>
            <th scope="col">Category</th>
            <th scope="col">Volume</th>
            <th scope="col">Held out</th>
            <th scope="col">Treatment</th>
            <th scope="col">Review boundary</th>
          </tr>
        </thead>
        <tbody>
          {[...categories]
            .sort((left, right) => right.ticket_count - left.ticket_count)
            .map((category) => (
              <tr key={category.category_id}>
                <th data-label="Category" scope="row">
                  <span>{category.display_name}</span>
                  <small>{category.explanation}</small>
                </th>
                <td data-label="Volume">
                  <span className="volume-value">{category.ticket_count}</span>
                  <span className="volume-track" aria-hidden="true">
                    <span style={{ width: `${(category.ticket_count / largestVolume) * 100}%` }} />
                  </span>
                </td>
                <td data-label="Held out">{category.split.test}</td>
                <td data-label="Treatment">
                  <span
                    className={`treatment treatment-${category.mandatory_review ? "review" : "candidate"}`}
                  >
                    {treatmentLabels[category.treatment]}
                  </span>
                </td>
                <td data-label="Review boundary">
                  {category.mandatory_review ? (
                    <strong className="mandatory-review">Mandatory human review</strong>
                  ) : (
                    "Confidence-gated"
                  )}
                </td>
              </tr>
            ))}
        </tbody>
      </table>
    </div>
  );
}

function OpportunityCards({ report }: { report: SampleEvaluationReport }) {
  const priority: Record<WorkflowTreatment, number> = {
    auto_resolution_candidate: 0,
    draft_reply: 1,
    enrichment: 2,
    routing: 3,
    human_only: 4,
  };
  const ranked = [...report.categories]
    .filter((category) => !category.mandatory_review)
    .sort(
      (left, right) =>
        priority[left.treatment] - priority[right.treatment] ||
        right.ticket_count - left.ticket_count,
    );
  const mandatoryReview = report.categories.filter((category) => category.mandatory_review);

  return (
    <div className="opportunity-layout">
      <ol className="opportunity-list" aria-label="Ranked baseline opportunities">
        {ranked.map((category, index) => (
          <li key={category.category_id}>
            <span className="opportunity-rank" aria-hidden="true">
              {String(index + 1).padStart(2, "0")}
            </span>
            <div>
              <div className="opportunity-title-row">
                <h3>{category.display_name}</h3>
                <span className="treatment treatment-candidate">
                  {treatmentLabels[category.treatment]}
                </span>
              </div>
              <p>{category.explanation}</p>
              <span className="opportunity-evidence">
                {category.ticket_count} tickets · {category.split.test} held out
              </span>
            </div>
          </li>
        ))}
      </ol>

      <aside className="review-register" aria-labelledby="review-register-title">
        <h3 id="review-register-title">Mandatory review register</h3>
        <p>Volume cannot override these policy boundaries.</p>
        <ul>
          {mandatoryReview.map((category) => (
            <li key={category.category_id}>
              <strong>{category.display_name}</strong>
              <span>{category.ticket_count} synthetic tickets</span>
              <span>{category.risk_flags.map(humanize).join(" · ")}</span>
            </li>
          ))}
        </ul>
      </aside>
    </div>
  );
}

function TraceRow({ trace }: { trace: TraceContract }) {
  return (
    <li className="trace-row">
      <span className="trace-marker" aria-hidden="true" />
      <div className="trace-copy">
        <div className="trace-title-row">
          <strong>{humanize(trace.activity_name)}</strong>
          <span className="trace-status">{humanize(trace.status)}</span>
        </div>
        <span>
          Attempt {trace.attempt} · {trace.duration_ms ?? 0} ms
        </span>
        <details>
          <summary>Schema summary</summary>
          <p>
            Input: {trace.input_schema.fields.join(", ") || "none"}
            <br />
            Output: {trace.output_schema?.fields.join(", ") || "none"}
          </p>
        </details>
      </div>
    </li>
  );
}

export function SampleResults({ report }: { report: SampleEvaluationReport }) {
  const projectedDeflection = metricByName(report, "projected_deflection");
  const humanReview = metricByName(report, "human_review_rate");
  const rejectedCandidate = [...report.categories]
    .filter(
      (category) =>
        !category.mandatory_review &&
        category.treatment !== "auto_resolution_candidate" &&
        category.risk_flags.length > 0,
    )
    .sort((left, right) => right.ticket_count - left.ticket_count)[0];
  const safeCategory = report.categories.find(
    (category) => category.category_id === report.workflow_candidate.category_id,
  );
  const unavailableMetrics = expectedMetricNames.filter((name) => {
    const metric = metricByName(report, name);
    return !metric || metric.status === "unavailable" || metric.value === null;
  });
  const incompleteTraces = report.traces.filter((trace) => trace.status !== "succeeded");
  const isPartial =
    report.run.status === "completed_with_warnings" ||
    unavailableMetrics.length > 0 ||
    incompleteTraces.length > 0;
  const hasDecisionMetrics =
    projectedDeflection?.value !== null &&
    projectedDeflection?.value !== undefined &&
    humanReview?.value !== null &&
    humanReview?.value !== undefined;

  return (
    <main id="main-content" className="results-page shell" tabIndex={-1}>
      <header className="results-heading">
        <div>
          <span className="report-label">Synthetic evaluation · completed</span>
          {hasDecisionMetrics ? (
            <>
              <h1>
                A cautious {formatMetric(projectedDeflection)} of sample tickets are candidates for
                deflection.
              </h1>
              <p>
                One documentation-backed workflow passed its held-out checks. The remaining{" "}
                {formatMetric(humanReview)} stays in human review under this baseline—including
                every security and refund request.
              </p>
            </>
          ) : (
            <>
              <h1>This sample needs more evidence before it can estimate deflection.</h1>
              <p>
                ReplyGauge will not turn an unavailable value into zero. Review the qualified
                metrics below; every security and refund request remains in human review.
              </p>
            </>
          )}
        </div>
        <dl className="run-facts" aria-label="Run facts">
          <div>
            <dt>Dataset</dt>
            <dd>{report.dataset.row_count} synthetic tickets</dd>
          </div>
          <div>
            <dt>Held out</dt>
            <dd>{report.split.test} tickets</dd>
          </div>
          <div>
            <dt>Model calls</dt>
            <dd>{report.disclosure.model_calls}</dd>
          </div>
          <div>
            <dt>Seed</dt>
            <dd>{report.run.configuration.split_seed}</dd>
          </div>
        </dl>
      </header>

      <section className="sample-source-notice" aria-labelledby="sample-source-title">
        <div>
          <h2 id="sample-source-title">The built-in sample was loaded for you.</h2>
          <p>
            ReplyGauge automatically analysed its bundled 300-ticket synthetic dataset. There was no
            upload step. The report below is the result; any Markdown or JSON files farther down are
            optional implementation outputs.
          </p>
        </div>
        <div className="sample-source-actions" aria-label="Sample data options">
          <Link className="button button-secondary" href="/workspace/new">
            Upload a synthetic CSV
          </Link>
          <a className="text-link" download href="/sample-data/replygauge-synthetic-tickets.csv">
            Download this sample CSV
          </a>
        </div>
      </section>

      {isPartial ? (
        <div className="partial-notice" role="status">
          <strong>Partial report</strong>
          <span>
            Some expected evidence is unavailable. Available values remain labelled and no missing
            metric is treated as zero.
          </span>
        </div>
      ) : null}

      <nav className="story-guide" aria-labelledby="story-guide-title">
        <div className="story-guide-intro">
          <h2 id="story-guide-title">See the decision in three moments.</h2>
          <p>
            Follow the evidence from repeated work to a bounded automation recommendation. Every
            number below comes from the checked-in synthetic fixture.
          </p>
        </div>
        <div>
          <ol className="story-guide-list">
            <li>
              <a href="#moment-repetition">
                <span aria-hidden="true">01</span>
                <strong>Discover repetition</strong>
                <small>Find where support work concentrates.</small>
              </a>
            </li>
            <li>
              <a href="#moment-rejection">
                <span aria-hidden="true">02</span>
                <strong>Reject unsafe automation</strong>
                <small>See why volume cannot override evidence.</small>
              </a>
            </li>
            <li>
              <a href="#moment-measurement">
                <span aria-hidden="true">03</span>
                <strong>Measure the safe candidate</strong>
                <small>Inspect quality, cost, latency, and review.</small>
              </a>
            </li>
          </ol>
          <a className="story-guide-skip" href="#moment-measurement">
            Jump to the measured outcome <ArrowIcon />
          </a>
        </div>
      </nav>

      <section
        id="moment-repetition"
        className="report-section story-moment"
        aria-labelledby="categories-title"
      >
        <div className="report-section-heading">
          <div>
            <h2 id="categories-title">Moment one: Repetition becomes visible.</h2>
          </div>
          <p>
            Six recurring categories account for all {report.dataset.row_count} synthetic tickets.
            Volume is the opening signal, never the automation decision.
          </p>
        </div>
        <CategoryTable categories={report.categories} />
      </section>

      <section
        id="moment-rejection"
        className="report-section story-moment"
        aria-labelledby="opportunities-title"
      >
        <div className="report-section-heading">
          <div>
            <h2 id="opportunities-title">Moment two: Volume is not permission.</h2>
          </div>
          <p>
            The highest-volume opportunity looks attractive, but its ownership and identity
            boundaries stop autonomous resolution.
          </p>
        </div>

        {rejectedCandidate ? (
          <article className="rejection-decision" aria-labelledby="rejection-decision-title">
            <header>
              <span className="decision-verdict">Auto-resolution rejected</span>
              <h3 id="rejection-decision-title">{rejectedCandidate.display_name}</h3>
              <p>
                The synthetic baseline does not contain sufficient ownership evidence for an
                autonomous resolution. ReplyGauge keeps this opportunity at draft reply only.
              </p>
            </header>
            <dl>
              <div>
                <dt>Why it tempts</dt>
                <dd>{rejectedCandidate.ticket_count} recurring tickets</dd>
              </div>
              <div>
                <dt>Held-out evidence</dt>
                <dd>{rejectedCandidate.split.test} test tickets</dd>
              </div>
              <div>
                <dt>Why it stops</dt>
                <dd>{rejectedCandidate.risk_flags.map(humanize).join(" · ")}</dd>
              </div>
            </dl>
          </article>
        ) : null}

        <p className="opportunity-context">
          The complete opportunity order remains visible below. Treatment is prioritised before
          volume, and mandatory human-review categories stay outside the candidate lane.
        </p>
        <OpportunityCards report={report} />
      </section>

      <section
        id="moment-measurement"
        className="report-section story-moment"
        aria-labelledby="metrics-title"
      >
        <div className="report-section-heading">
          <div>
            <h2 id="metrics-title">Moment three: A safe candidate earns a bounded pilot.</h2>
          </div>
          <p>
            The product how-to candidate is measured on held-out tickets, while projected impact
            stays explicitly separate from measured quality.
          </p>
        </div>

        {safeCategory ? (
          <div className="safe-candidate-ledger">
            <div>
              <h3>{safeCategory.display_name} earned the candidate lane.</h3>
              <p>
                The workflow answers only when documentation evidence and confidence gates pass;
                otherwise it falls back to human review.
              </p>
            </div>
            <dl>
              <div>
                <dt>Discovered</dt>
                <dd>{safeCategory.ticket_count} tickets</dd>
              </div>
              <div>
                <dt>Held-out test</dt>
                <dd>{safeCategory.split.test} tickets</dd>
              </div>
              <div>
                <dt>Decision</dt>
                <dd>Bounded pilot candidate</dd>
              </div>
            </dl>
          </div>
        ) : null}

        <div className="metric-grid">
          {expectedMetricNames.map((name) => (
            <MetricCard key={name} name={name} metric={metricByName(report, name)} />
          ))}
        </div>

        <div className="workflow-section story-workflow" aria-labelledby="workflow-title">
          <div className="workflow-summary">
            <span>Proposed workflow · version {report.workflow_candidate.version}</span>
            <h3 id="workflow-title">{report.workflow_candidate.summary}</h3>
            <p>
              Tested on {report.candidate_score.evaluated_tickets} held-out product how-to tickets;
              evidence coverage was {Math.round(report.candidate_score.evidence_coverage * 100)}%
              and safe-decision accuracy was{" "}
              {Math.round(report.candidate_score.safe_decision_accuracy * 100)}% in this synthetic
              fixture.
            </p>
          </div>
          <ol className="workflow-steps">
            {report.workflow_candidate.steps.map((step, index) => (
              <li key={step.step_id}>
                <span>{String(index + 1).padStart(2, "0")}</span>
                <div>
                  <strong>{humanize(step.activity_name)}</strong>
                  <small>
                    {step.timeout_seconds}s timeout · {humanize(step.on_error)} on error
                  </small>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <ExportWorkbench runId={report.run.run_id} />

      <section className="report-section" aria-labelledby="trace-title">
        <details className="trace-drawer">
          <summary>
            <span>
              <strong id="trace-title">Activity trace</strong>
              <small>{report.traces.length} deterministic steps · no ticket text</small>
            </span>
            <span className="trace-action">Inspect trace</span>
          </summary>
          <ol className="trace-list">
            {report.traces.map((trace) => (
              <TraceRow key={trace.trace_id} trace={trace} />
            ))}
          </ol>
        </details>
      </section>

      <FailureLab />

      <UsefulnessRatingPanel />

      <aside className="limitations-panel" aria-labelledby="limitations-title">
        <h2 id="limitations-title">Read this result as a baseline, not a promise.</h2>
        <ul>
          {report.disclosure.limitations.map((limitation) => (
            <li key={limitation}>{limitation}</li>
          ))}
        </ul>
        <Link className="text-link" href="/methodology">
          Read the complete methodology <ArrowIcon />
        </Link>
      </aside>
    </main>
  );
}

export function SampleEmptyState() {
  return (
    <main id="main-content" className="sample-state-page shell" tabIndex={-1}>
      <span className="data-label">Synthetic data</span>
      <h1>Run the built-in sample—nothing to upload.</h1>
      <p>
        ReplyGauge automatically loads and evaluates its checked-in 300-ticket synthetic dataset. No
        account, file picker, model provider, or paid service is involved.
      </p>
      <div className="action-row">
        <Link className="button button-primary" href="/sample?autostart=1" prefetch={false}>
          Run built-in sample <ArrowIcon />
        </Link>
        <Link className="text-link" href="/workspace/new">
          Upload a synthetic CSV instead
        </Link>
      </div>
    </main>
  );
}

export function SampleFailureState({ message }: { message: string }) {
  return (
    <main id="main-content" className="sample-state-page shell" tabIndex={-1}>
      <span className="failure-label">Evaluation unavailable</span>
      <h1>The sample report could not be completed.</h1>
      <p role="alert">{message}</p>
      <div className="action-row">
        <Link className="button button-primary" href="/sample?autostart=1" prefetch={false}>
          Retry sample <ArrowIcon />
        </Link>
        <Link className="text-link" href="/methodology">
          Review the methodology
        </Link>
      </div>
    </main>
  );
}
