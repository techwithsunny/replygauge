ALTER TABLE application.tickets
  ADD COLUMN resolution_minutes double precision,
  ADD COLUMN knowledge_refs_json jsonb NOT NULL DEFAULT '[]'::jsonb,
  ADD CONSTRAINT tickets_resolution_minutes_nonnegative
    CHECK (resolution_minutes IS NULL OR resolution_minutes >= 0),
  ADD CONSTRAINT tickets_knowledge_refs_array
    CHECK (jsonb_typeof(knowledge_refs_json) = 'array');

CREATE TABLE application.opportunity_scoring_runs (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  dataset_id uuid NOT NULL REFERENCES application.datasets(id) ON DELETE CASCADE,
  analysis_id uuid NOT NULL REFERENCES application.category_analyses(id) ON DELETE CASCADE,
  scoring_version text NOT NULL,
  result_json jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (analysis_id, scoring_version)
);

CREATE TABLE application.opportunity_scores (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  dataset_id uuid NOT NULL REFERENCES application.datasets(id) ON DELETE CASCADE,
  scoring_id uuid NOT NULL REFERENCES application.opportunity_scoring_runs(id) ON DELETE CASCADE,
  category_id uuid NOT NULL REFERENCES application.categories(id) ON DELETE CASCADE,
  rank integer NOT NULL CHECK (rank > 0),
  score double precision NOT NULL CHECK (score BETWEEN 0 AND 1),
  mandatory_review boolean NOT NULL,
  risk_flags text[] NOT NULL DEFAULT '{}',
  component_scores_json jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (scoring_id, category_id),
  UNIQUE (scoring_id, rank)
);

CREATE INDEX opportunity_scoring_runs_workspace_dataset_idx
  ON application.opportunity_scoring_runs (workspace_id, dataset_id);

CREATE INDEX opportunity_scores_workspace_dataset_idx
  ON application.opportunity_scores (workspace_id, dataset_id);

ALTER TABLE application.opportunity_scoring_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.opportunity_scoring_runs FORCE ROW LEVEL SECURITY;
CREATE POLICY opportunity_scoring_runs_workspace_scope ON application.opportunity_scoring_runs
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);

ALTER TABLE application.opportunity_scores ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.opportunity_scores FORCE ROW LEVEL SECURITY;
CREATE POLICY opportunity_scores_workspace_scope ON application.opportunity_scores
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);
