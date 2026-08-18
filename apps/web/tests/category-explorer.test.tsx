import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import {
  CategoryExplorer,
  DraftDecisionPanel,
  type CategoryAnalysisReport,
  type DraftDecisionReport,
  type OpportunityScoringReport,
  type WorkflowCandidateGenerationReport,
} from "../src/components/category-explorer";

const analysis: CategoryAnalysisReport = {
  analysis_id: "40000000-0000-4000-8000-000000000004",
  categories: [
    {
      category_id: "60000000-0000-4000-8000-000000000006",
      disposition: "stable",
      historical_labels: [{ label: "product_how_to", train_count: 18 }],
      name: "Product how to",
      representative_evidence: [
        {
          redacted_text: "[Synthetic sample] A redacted setup question with no customer data.",
          ticket_id: "syn-ticket-0001",
        },
      ],
      stability_score: 0.91,
      test_count: 4,
      ticket_count: 26,
      train_count: 18,
      validation_count: 4,
    },
  ],
  dataset_id: "30000000-0000-4000-8000-000000000003",
  embedding_version: "local-hashing-256-v1",
  methodology_note: "Taxonomy uses train tickets only.",
  naming_version: "tfidf-historical-v1",
  split: { test: 15, train: 70, validation: 15 },
  split_seed: 20_260_817,
  stability_score: 0.88,
  status: "completed",
};

const scoring: OpportunityScoringReport = {
  analysis_id: analysis.analysis_id,
  dataset_id: analysis.dataset_id,
  methodology_note:
    "Scores are train-only heuristics; mandatory-review policy overrides volume and value.",
  opportunities: [
    {
      category_id: analysis.categories[0]!.category_id,
      components: [
        {
          formula: "train tickets with evidence / train tickets",
          key: "evidence_coverage",
          label: "Evidence coverage",
          sample_size: 18,
          score: 0.94,
          status: "heuristic",
          weight: 0.18,
        },
        {
          formula: "mean token overlap with train-resolution medoid",
          key: "resolution_consistency",
          label: "Resolution consistency",
          sample_size: 18,
          score: 0.82,
          status: "heuristic",
          weight: 0.18,
        },
      ],
      explanation: "Ranked from train-only evidence using published component weights.",
      mandatory_review: false,
      rank: 1,
      risk_flags: [],
      score: 0.79,
    },
  ],
  scoring_id: "50000000-0000-4000-8000-000000000005",
  scoring_version: "opportunity-scoring-v1",
  status: "completed",
};

const generation: WorkflowCandidateGenerationReport = {
  candidates: [
    {
      category_id: analysis.categories[0]!.category_id,
      reasons_against_automation: [
        "Held-out evaluation is still required before any pilot recommendation.",
      ],
      reasons_for_automation: ["Historical evidence is present for 94% of train examples."],
      risk_flags: [],
      steps: [
        {
          activity_name: "retrieve_allowed_evidence",
          input_fields: ["ticket_id", "category_id"],
          on_error: "human_review",
          output_fields: ["evidence_ids", "evidence_coverage"],
          required_evidence: ["redacted_ticket", "knowledge_item"],
          requires_human_approval: false,
          step_id: "retrieve-evidence",
          timeout_seconds: 15,
        },
      ],
      summary: "Pilot evidence-backed replies behind confidence and human-review gates.",
      thresholds: { minimum_confidence_score: 0.95, minimum_evidence_coverage: 0.9 },
      treatment: "auto_resolution_candidate",
      workflow_candidate_id: "70000000-0000-4000-8000-000000000007",
    },
  ],
  dataset_id: analysis.dataset_id,
  generation_id: "80000000-0000-4000-8000-000000000008",
  generator_version: "1.0.0",
  methodology_note: "Deterministic design recommendations.",
  scoring_id: scoring.scoring_id,
};

const abstention: DraftDecisionReport = {
  category_id: analysis.categories[0]!.category_id,
  citations: [],
  confidence_components: [
    {
      explanation: "Supported factual claims divided by all factual claims.",
      key: "retrieval_coverage",
      label: "Citation coverage",
      score: 0,
    },
  ],
  confidence_rubric_score: 0,
  dataset_id: analysis.dataset_id,
  decision: "insufficient_evidence",
  decision_policy_version: "1.0.0",
  draft: null,
  draft_decision_id: "90000000-0000-4000-8000-000000000009",
  evidence_pack_id: "91000000-0000-4000-8000-000000000009",
  methodology_note: "Confidence is a deterministic rubric, not model self-confidence.",
  minimum_confidence_score: 0.85,
  minimum_evidence_coverage: 0.8,
  missing_information: ["A verified setup procedure is required."],
  model_configuration_id: "deterministic-fake-v1",
  prompt_version: "1.0.0",
  reasons: ["The available evidence is insufficient to construct a supported draft."],
  risk_flags: [],
  ticket_id: "92000000-0000-4000-8000-000000000009",
};

describe("category explorer", () => {
  it("offers the scoring action while keeping discovered evidence visible", () => {
    const html = renderToStaticMarkup(
      <CategoryExplorer
        analysis={analysis}
        generation={null}
        isBuilding={false}
        onBuildRecommendations={() => undefined}
        scoring={null}
      />,
    );

    expect(html).toContain("Automation opportunity explorer");
    expect(html).toContain("Representative redacted examples");
    expect(html).toContain("[Synthetic sample]");
    expect(html).toContain("Score and recommend");
    expect(html).toContain("Not scored");
  });

  it("shows weighted evidence, counterarguments and the complete workflow step", () => {
    const html = renderToStaticMarkup(
      <CategoryExplorer
        analysis={analysis}
        generation={generation}
        isBuilding={false}
        onBuildRecommendations={() => undefined}
        scoring={scoring}
      />,
    );

    expect(html).toContain("79% opportunity");
    expect(html).toContain("Resolution consistency");
    expect(html).toContain("mean token overlap with train-resolution medoid");
    expect(html).toContain("No mandatory-review flag");
    expect(html).toContain("Reasons against");
    expect(html).toContain("Held-out evaluation is still required");
    expect(html).toContain("Retrieve Allowed Evidence");
    expect(html).toContain("Human approval: not required");
    expect(html).toContain("Test one held-out ticket");
    expect(html).not.toContain("Score and recommend");
  });

  it("presents insufficient evidence as a deliberate abstention with rubric inputs", () => {
    const html = renderToStaticMarkup(
      <DraftDecisionPanel
        decision={abstention}
        error=""
        isEvaluating={false}
        onEvaluate={() => undefined}
      />,
    );

    expect(html).toContain("Insufficient evidence to draft");
    expect(html).toContain("expected safety outcome, not a failed answer");
    expect(html).toContain("No draft was presented as an answer");
    expect(html).toContain("These are policy inputs, not model probabilities");
    expect(html).toContain("Citation coverage");
    expect(html).not.toContain("Evidence-backed draft");
  });
});
