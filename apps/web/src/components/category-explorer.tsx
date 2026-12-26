"use client";

import { useMemo, useState } from "react";

import { AiConsent } from "./ai-consent";

export interface CategoryAnalysisReport {
  readonly analysis_id: string;
  readonly dataset_id: string;
  readonly status: "completed";
  readonly split_seed: number;
  readonly split: {
    readonly train: number;
    readonly validation: number;
    readonly test: number;
  };
  readonly embedding_version: string;
  readonly naming_version: string;
  readonly stability_score: number;
  readonly methodology_note: string;
  readonly categories: readonly DiscoveredCategory[];
}

interface DiscoveredCategory {
  readonly category_id: string;
  readonly name: string;
  readonly disposition: "stable" | "human_review";
  readonly ticket_count: number;
  readonly train_count: number;
  readonly validation_count: number;
  readonly test_count: number;
  readonly stability_score: number;
  readonly historical_labels: readonly { readonly label: string; readonly train_count: number }[];
  readonly representative_evidence: readonly {
    readonly ticket_id: string;
    readonly redacted_text: string;
  }[];
}

interface OpportunityComponent {
  readonly key: string;
  readonly label: string;
  readonly score: number;
  readonly weight: number;
  readonly status: "heuristic" | "directional" | "unavailable";
  readonly formula: string;
  readonly sample_size: number;
}

interface OpportunityScore {
  readonly category_id: string;
  readonly rank: number;
  readonly score: number;
  readonly mandatory_review: boolean;
  readonly risk_flags: readonly string[];
  readonly components: readonly OpportunityComponent[];
  readonly explanation: string;
}

export interface OpportunityScoringReport {
  readonly scoring_id: string;
  readonly analysis_id: string;
  readonly dataset_id: string;
  readonly status: "completed";
  readonly scoring_version: string;
  readonly opportunities: readonly OpportunityScore[];
  readonly methodology_note: string;
}

interface WorkflowStep {
  readonly step_id: string;
  readonly activity_name: string;
  readonly input_fields: readonly string[];
  readonly output_fields: readonly string[];
  readonly required_evidence: readonly string[];
  readonly timeout_seconds: number;
  readonly on_error: string;
  readonly requires_human_approval: boolean;
}

interface WorkflowCandidate {
  readonly workflow_candidate_id: string;
  readonly category_id: string;
  readonly treatment: string;
  readonly summary: string;
  readonly reasons_for_automation: readonly string[];
  readonly reasons_against_automation: readonly string[];
  readonly risk_flags: readonly string[];
  readonly thresholds: {
    readonly minimum_evidence_coverage: number;
    readonly minimum_confidence_score: number;
  };
  readonly steps: readonly WorkflowStep[];
}

export interface WorkflowCandidateGenerationReport {
  readonly generation_id: string;
  readonly dataset_id: string;
  readonly scoring_id: string;
  readonly generator_version: string;
  readonly candidates: readonly WorkflowCandidate[];
  readonly methodology_note: string;
}

export interface DraftDecisionReport {
  readonly draft_decision_id: string;
  readonly dataset_id: string;
  readonly category_id: string;
  readonly ticket_id: string;
  readonly evidence_pack_id: string;
  readonly decision_policy_version: string;
  readonly decision: "draft_ready" | "needs_human_review" | "insufficient_evidence";
  readonly draft: string | null;
  readonly citations: readonly {
    readonly evidence_id: string;
    readonly source_type: string;
    readonly source_id: string;
    readonly redacted_excerpt: string | null;
    readonly claim_ids: readonly string[];
  }[];
  readonly risk_flags: readonly string[];
  readonly missing_information: readonly string[];
  readonly confidence_components: readonly {
    readonly key: string;
    readonly label: string;
    readonly score: number;
    readonly explanation: string;
  }[];
  readonly confidence_rubric_score: number;
  readonly minimum_confidence_score: number;
  readonly minimum_evidence_coverage: number;
  readonly reasons: readonly string[];
  readonly model_configuration_id: string;
  readonly prompt_version: string;
  readonly methodology_note: string;
}

interface CategoryExplorerProps {
  readonly analysis: CategoryAnalysisReport;
  readonly scoring: OpportunityScoringReport | null;
  readonly generation: WorkflowCandidateGenerationReport | null;
  readonly isBuilding: boolean;
  readonly onBuildRecommendations: () => void;
}

export function CategoryExplorer({
  analysis,
  scoring,
  generation,
  isBuilding,
  onBuildRecommendations,
}: CategoryExplorerProps) {
  const [draftDecisions, setDraftDecisions] = useState<Record<string, DraftDecisionReport>>({});
  const [draftError, setDraftError] = useState("");
  const [evaluatingCategoryId, setEvaluatingCategoryId] = useState<string | null>(null);
  const orderedCategories = useMemo(() => {
    if (!scoring) return analysis.categories;
    const rankByCategory = new Map(
      scoring.opportunities.map((opportunity) => [opportunity.category_id, opportunity.rank]),
    );
    return [...analysis.categories].sort(
      (left, right) =>
        (rankByCategory.get(left.category_id) ?? Number.MAX_SAFE_INTEGER) -
        (rankByCategory.get(right.category_id) ?? Number.MAX_SAFE_INTEGER),
    );
  }, [analysis.categories, scoring]);
  const [selectedId, setSelectedId] = useState(orderedCategories[0]?.category_id ?? "");
  const selected =
    orderedCategories.find((category) => category.category_id === selectedId) ??
    orderedCategories[0];
  if (!selected) return null;
  const selectedCategoryId = selected.category_id;

  const opportunity = scoring?.opportunities.find(
    (item) => item.category_id === selectedCategoryId,
  );
  const candidate = generation?.candidates.find((item) => item.category_id === selectedCategoryId);
  const draftDecision = draftDecisions[selectedCategoryId] ?? null;
  const consistency = opportunity?.components.find(
    (component) => component.key === "resolution_consistency",
  );
  const evidenceCoverage = opportunity?.components.find(
    (component) => component.key === "evidence_coverage",
  );

  async function evaluateHeldOutDraft() {
    setDraftError("");
    setEvaluatingCategoryId(selectedCategoryId);
    try {
      const response = await fetch(
        `/api/private/datasets/${analysis.dataset_id}/draft-decisions/generate`,
        {
          body: JSON.stringify({ category_id: selectedCategoryId }),
          headers: { "content-type": "application/json" },
          method: "POST",
        },
      );
      const payload: unknown = await response.json();
      if (!response.ok) {
        const detail =
          typeof payload === "object" && payload !== null && "detail" in payload
            ? String(payload.detail)
            : "The held-out safety check could not complete.";
        throw new Error(detail);
      }
      const decision = payload as DraftDecisionReport;
      setDraftDecisions((current) => ({ ...current, [selectedCategoryId]: decision }));
    } catch (error) {
      setDraftError(
        error instanceof Error ? error.message : "The safety check could not complete.",
      );
    } finally {
      setEvaluatingCategoryId(null);
    }
  }

  return (
    <section className="category-explorer" aria-labelledby="category-explorer-title">
      <header className="category-explorer-heading">
        <div>
          <span className="data-label">Category evidence</span>
          <h2 id="category-explorer-title">Automation opportunity explorer</h2>
          <p>
            {scoring?.methodology_note ?? analysis.methodology_note} Select a category to inspect
            the train evidence and safety boundary.
          </p>
        </div>
        <span className="validation-status validation-status-valid">Taxonomy completed</span>
      </header>

      <dl className="category-run-ledger">
        <div>
          <dt>Train / validation / test</dt>
          <dd>
            {analysis.split.train} / {analysis.split.validation} / {analysis.split.test}
          </dd>
        </div>
        <div>
          <dt>Split seed</dt>
          <dd>{analysis.split_seed}</dd>
        </div>
        <div>
          <dt>Taxonomy stability</dt>
          <dd>{analysis.stability_score.toFixed(2)}</dd>
        </div>
        <div>
          <dt>Scoring policy</dt>
          <dd>{scoring ? "v1" : "Not run"}</dd>
        </div>
      </dl>

      <div className="category-explorer-grid">
        <nav className="category-index" aria-label="Discovered categories">
          {orderedCategories.map((category) => {
            const indexedOpportunity = scoring?.opportunities.find(
              (item) => item.category_id === category.category_id,
            );
            const indexedCandidate = generation?.candidates.find(
              (item) => item.category_id === category.category_id,
            );
            const active = category.category_id === selected.category_id;
            return (
              <button
                aria-controls="selected-category-evidence"
                aria-pressed={active}
                className={active ? "category-index-active" : undefined}
                key={category.category_id}
                onClick={() => setSelectedId(category.category_id)}
                type="button"
              >
                <span>{indexedOpportunity ? `Rank ${indexedOpportunity.rank}` : "Discovered"}</span>
                <strong>{category.name}</strong>
                <small>
                  {indexedOpportunity
                    ? `${formatPercent(indexedOpportunity.score)} opportunity · ${treatmentLabel(
                        indexedCandidate?.treatment ?? "pending",
                      )}`
                    : `${category.ticket_count} tickets · ${
                        category.disposition === "stable" ? "stable" : "human review"
                      }`}
                </small>
              </button>
            );
          })}
        </nav>

        <article className="category-evidence" id="selected-category-evidence">
          <header className="category-evidence-heading">
            <div>
              <span>
                {opportunity ? `Opportunity rank ${opportunity.rank}` : "Discovered category"}
              </span>
              <h3>{selected.name}</h3>
              <p>
                {selected.ticket_count} tickets · {selected.train_count} train ·{" "}
                {selected.test_count} held out
              </p>
            </div>
            <span
              className={`validation-status validation-status-${
                opportunity?.mandatory_review || selected.disposition === "human_review"
                  ? "invalid"
                  : "valid"
              }`}
            >
              {candidate
                ? treatmentLabel(candidate.treatment)
                : selected.disposition === "stable"
                  ? "Stable"
                  : "Human review"}
            </span>
          </header>

          <dl className="category-evidence-ledger">
            <div>
              <dt>Opportunity score</dt>
              <dd>{opportunity ? formatPercent(opportunity.score) : "Not scored"}</dd>
            </div>
            <div>
              <dt>Resolution consistency</dt>
              <dd>{metricValue(consistency)}</dd>
            </div>
            <div>
              <dt>Evidence coverage</dt>
              <dd>{metricValue(evidenceCoverage)}</dd>
            </div>
          </dl>

          <section className="category-evidence-section" aria-labelledby="risk-boundary-title">
            <div className="category-section-heading">
              <h4 id="risk-boundary-title">Risk boundary</h4>
              <span>{opportunity?.explanation ?? "Run scoring to evaluate policy risks."}</span>
            </div>
            {opportunity?.risk_flags.length ? (
              <ul className="risk-register">
                {opportunity.risk_flags.map((flag) => (
                  <li key={flag}>{humanize(flag)} · mandatory human review</li>
                ))}
              </ul>
            ) : (
              <p className="evidence-empty">
                No mandatory-review flag was found by this heuristic. Held-out evaluation is still
                required.
              </p>
            )}
          </section>

          <section className="category-evidence-section" aria-labelledby="history-title">
            <div className="category-section-heading">
              <h4 id="history-title">Historical consistency</h4>
              <span>Train evidence only</span>
            </div>
            <dl className="historical-register">
              {selected.historical_labels.length ? (
                selected.historical_labels.map((label) => (
                  <div key={label.label}>
                    <dt>{humanize(label.label)}</dt>
                    <dd>{label.train_count} train tickets</dd>
                  </div>
                ))
              ) : (
                <div>
                  <dt>Historical label</dt>
                  <dd>Unavailable</dd>
                </div>
              )}
            </dl>
          </section>

          <section className="category-evidence-section" aria-labelledby="examples-title">
            <div className="category-section-heading">
              <h4 id="examples-title">Representative redacted examples</h4>
              <span>{selected.representative_evidence.length} shown</span>
            </div>
            {selected.representative_evidence.length ? (
              <ol className="category-examples">
                {selected.representative_evidence.map((example) => (
                  <li key={example.ticket_id}>
                    <span>Evidence {shortId(example.ticket_id)}</span>
                    <p>{example.redacted_text}</p>
                  </li>
                ))}
              </ol>
            ) : (
              <p className="evidence-empty">No representative train example is available.</p>
            )}
          </section>

          {opportunity ? (
            <details className="score-explanation">
              <summary>Inspect weighted score explanation</summary>
              <div className="score-table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Component</th>
                      <th scope="col">Score</th>
                      <th scope="col">Weight</th>
                      <th scope="col">Evidence</th>
                    </tr>
                  </thead>
                  <tbody>
                    {opportunity.components.map((component) => (
                      <tr key={component.key}>
                        <th data-label="Component" scope="row">
                          {component.label}
                        </th>
                        <td data-label="Score">{formatPercent(component.score)}</td>
                        <td data-label="Weight">{formatWeight(component.weight)}</td>
                        <td data-label="Evidence">
                          <span className={`metric-state metric-state-${component.status}`}>
                            {component.status}
                          </span>
                          <small>
                            {component.formula} · n={component.sample_size}
                          </small>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          ) : null}

          {candidate ? <WorkflowRecommendation candidate={candidate} /> : null}
          {candidate ? (
            <AiConsent
              datasetId={analysis.dataset_id}
              // Drafts made before the choice came from the built-in check, so offer a new test.
              onGranted={() => setDraftDecisions({})}
            />
          ) : null}
          {candidate ? (
            <DraftDecisionPanel
              decision={draftDecision}
              error={draftError}
              isEvaluating={evaluatingCategoryId === selectedCategoryId}
              onEvaluate={() => void evaluateHeldOutDraft()}
            />
          ) : null}
        </article>
      </div>

      {!generation ? (
        <div className="category-recommendation-action">
          <div>
            <h3>{scoring ? "Complete workflow recommendations" : "Score the opportunity set"}</h3>
            <p>
              Apply published component weights and generate typed, non-executing workflow designs
              with human-review fallbacks.
            </p>
          </div>
          <button
            className="button button-primary"
            disabled={isBuilding}
            onClick={onBuildRecommendations}
            type="button"
          >
            {isBuilding ? "Building recommendations…" : "Score and recommend"}
          </button>
        </div>
      ) : null}

      <footer className="category-explorer-footer">
        Embeddings <code>{analysis.embedding_version}</code> · Naming{" "}
        <code>{analysis.naming_version}</code>
        {scoring ? ` · Scoring ${scoring.scoring_version}` : ""}
        {generation ? ` · Generator ${generation.generator_version}` : ""}. Examples are redacted
        and selected from train tickets only.
      </footer>
    </section>
  );
}

export function DraftDecisionPanel({
  decision,
  error,
  isEvaluating,
  onEvaluate,
}: {
  readonly decision: DraftDecisionReport | null;
  readonly error: string;
  readonly isEvaluating: boolean;
  readonly onEvaluate: () => void;
}) {
  if (!decision) {
    return (
      <section className="draft-decision draft-decision-pending" aria-labelledby="draft-title">
        <div>
          <span className="data-label">Held-out safety check</span>
          <h4 id="draft-title">Test the recommendation before trusting it</h4>
          <p>
            ReplyGauge will select one unseen ticket, retrieve train-only evidence, and apply the
            published abstention and human-review policy.
          </p>
          {error ? <p className="draft-decision-error">{error}</p> : null}
        </div>
        <button
          className="button button-secondary"
          disabled={isEvaluating}
          onClick={onEvaluate}
          type="button"
        >
          {isEvaluating ? "Testing held-out ticket…" : "Test one held-out ticket"}
        </button>
      </section>
    );
  }

  const presentation = decisionPresentation(decision.decision);
  return (
    <section className={`draft-decision draft-decision-${decision.decision}`} aria-live="polite">
      <header>
        <div>
          <span className="data-label">Held-out decision</span>
          <h4>{presentation.title}</h4>
          <p>{presentation.explanation}</p>
        </div>
        <span className="draft-decision-badge">{presentation.badge}</span>
      </header>

      {decision.draft ? (
        <blockquote className="draft-copy">
          <span>Evidence-backed draft</span>
          <p>{decision.draft}</p>
        </blockquote>
      ) : (
        <div className="safe-abstention">
          <strong>No draft was presented as an answer.</strong>
          <p>{decision.reasons.join(" ")}</p>
        </div>
      )}

      {decision.risk_flags.length ? (
        <ul className="risk-register">
          {decision.risk_flags.map((risk) => (
            <li key={risk}>{humanize(risk)} · policy override</li>
          ))}
        </ul>
      ) : null}

      <div className="confidence-rubric">
        <div className="confidence-rubric-heading">
          <div>
            <h5>Measurable confidence rubric</h5>
            <p>These are policy inputs, not model probabilities.</p>
          </div>
          <strong>{Math.round(decision.confidence_rubric_score * 100)} / 100</strong>
        </div>
        <dl>
          {decision.confidence_components.map((component) => (
            <div key={component.key}>
              <dt>{component.label}</dt>
              <dd>
                {Math.round(component.score * 100)} / 100
                <small>{component.explanation}</small>
              </dd>
            </div>
          ))}
        </dl>
      </div>

      {decision.missing_information.length ? (
        <div className="missing-information">
          <h5>Evidence needed before drafting</h5>
          <ul>
            {decision.missing_information.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {decision.citations.length ? (
        <ol className="draft-citations">
          {decision.citations.map((citation) => (
            <li key={citation.evidence_id}>
              <span>{citation.source_id}</span>
              <p>{citation.redacted_excerpt}</p>
            </li>
          ))}
        </ol>
      ) : null}

      <footer>
        Policy <code>{decision.decision_policy_version}</code> · Prompt{" "}
        <code>{decision.prompt_version}</code> · Configuration{" "}
        <code>{decision.model_configuration_id}</code>
      </footer>
    </section>
  );
}

function decisionPresentation(decision: DraftDecisionReport["decision"]): {
  title: string;
  badge: string;
  explanation: string;
} {
  if (decision === "draft_ready") {
    return {
      badge: "Draft ready",
      explanation: "The draft passed active-citation, evidence, confidence, and risk gates.",
      title: "Supported draft available",
    };
  }
  if (decision === "needs_human_review") {
    return {
      badge: "Human review",
      explanation: "ReplyGauge intentionally abstained and routed this ticket to a person.",
      title: "Human review required",
    };
  }
  return {
    badge: "Safely abstained",
    explanation: "This is an expected safety outcome, not a failed answer.",
    title: "Insufficient evidence to draft",
  };
}

function WorkflowRecommendation({ candidate }: { candidate: WorkflowCandidate }) {
  return (
    <section className="workflow-recommendation" aria-labelledby="workflow-recommendation-title">
      <header>
        <div>
          <h4 id="workflow-recommendation-title">Recommended treatment</h4>
          <p>{candidate.summary}</p>
        </div>
        <span>{treatmentLabel(candidate.treatment)}</span>
      </header>
      <div className="recommendation-reasons">
        <div>
          <h5>Reasons for</h5>
          <ul>
            {candidate.reasons_for_automation.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </div>
        <div>
          <h5>Reasons against</h5>
          <ul>
            {candidate.reasons_against_automation.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </div>
      </div>
      <dl className="workflow-thresholds">
        <div>
          <dt>Minimum evidence</dt>
          <dd>{formatPercent(candidate.thresholds.minimum_evidence_coverage)}</dd>
        </div>
        <div>
          <dt>Minimum confidence</dt>
          <dd>{formatPercent(candidate.thresholds.minimum_confidence_score)}</dd>
        </div>
      </dl>
      <ol className="workflow-steps">
        {candidate.steps.map((step, index) => (
          <li key={step.step_id}>
            <span>{String(index + 1).padStart(2, "0")}</span>
            <div>
              <strong>{humanize(step.activity_name)}</strong>
              <p>
                Input: {step.input_fields.join(", ")} · Output: {step.output_fields.join(", ")}
              </p>
              <small>
                Evidence: {step.required_evidence.map(humanize).join(", ") || "None"} · Timeout{" "}
                {step.timeout_seconds}s · Error: {humanize(step.on_error)} · Human approval:{" "}
                {step.requires_human_approval ? "required" : "not required"}
              </small>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}

function metricValue(component: OpportunityComponent | undefined): string {
  if (!component || component.status === "unavailable") return "Unavailable";
  return formatPercent(component.score);
}

function formatPercent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

function formatWeight(value: number): string {
  return `${value < 0 ? "−" : ""}${Math.round(Math.abs(value) * 100)}%`;
}

function humanize(value: string): string {
  return value.replaceAll("_", " ").replace(/\b\w/g, (character) => character.toUpperCase());
}

function shortId(value: string): string {
  return value.length > 12 ? `${value.slice(0, 8)}…` : value;
}

function treatmentLabel(value: string): string {
  const labels: Record<string, string> = {
    auto_resolution_candidate: "Auto-resolution candidate",
    draft_reply: "Draft reply",
    enrichment: "Enrichment",
    human_only: "Human only",
    pending: "Recommendation pending",
    routing: "Routing",
  };
  return labels[value] ?? humanize(value);
}
