CREATE TABLE application.workflow_candidate_runs (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  dataset_id uuid NOT NULL REFERENCES application.datasets(id) ON DELETE CASCADE,
  scoring_id uuid NOT NULL REFERENCES application.opportunity_scoring_runs(id) ON DELETE CASCADE,
  generator_version text NOT NULL,
  result_json jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (scoring_id, generator_version)
);

CREATE TABLE application.workflow_candidates (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  dataset_id uuid NOT NULL REFERENCES application.datasets(id) ON DELETE CASCADE,
  run_id uuid NOT NULL REFERENCES application.workflow_candidate_runs(id) ON DELETE CASCADE,
  category_id uuid NOT NULL REFERENCES application.categories(id) ON DELETE CASCADE,
  version text NOT NULL,
  treatment text NOT NULL CHECK (
    treatment IN (
      'routing', 'enrichment', 'draft_reply', 'auto_resolution_candidate', 'human_only'
    )
  ),
  candidate_json jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (run_id, category_id)
);

CREATE INDEX workflow_candidate_runs_workspace_dataset_idx
  ON application.workflow_candidate_runs (workspace_id, dataset_id);

CREATE INDEX workflow_candidates_workspace_dataset_idx
  ON application.workflow_candidates (workspace_id, dataset_id);

ALTER TABLE application.workflow_candidate_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.workflow_candidate_runs FORCE ROW LEVEL SECURITY;
CREATE POLICY workflow_candidate_runs_workspace_scope ON application.workflow_candidate_runs
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);

ALTER TABLE application.workflow_candidates ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.workflow_candidates FORCE ROW LEVEL SECURITY;
CREATE POLICY workflow_candidates_workspace_scope ON application.workflow_candidates
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);
