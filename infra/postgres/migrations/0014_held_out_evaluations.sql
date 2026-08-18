CREATE TABLE application.held_out_evaluations (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  dataset_id uuid NOT NULL REFERENCES application.datasets(id) ON DELETE CASCADE,
  generation_id uuid NOT NULL
    REFERENCES application.workflow_candidate_runs(id) ON DELETE CASCADE,
  evaluator_version text NOT NULL,
  configuration_json jsonb NOT NULL,
  result_json jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (generation_id, evaluator_version, configuration_json)
);

CREATE TABLE application.evaluation_results (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  evaluation_id uuid NOT NULL
    REFERENCES application.held_out_evaluations(id) ON DELETE CASCADE,
  metric_name text NOT NULL,
  value double precision,
  unit text NOT NULL CHECK (unit IN ('ratio', 'usd', 'milliseconds')),
  status text NOT NULL CHECK (
    status IN ('measured', 'estimated', 'heuristic', 'directional', 'unavailable')
  ),
  sample_size integer NOT NULL CHECK (sample_size >= 0),
  definition_version text NOT NULL,
  details_json jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (evaluation_id, metric_name),
  CHECK ((status = 'unavailable') = (value IS NULL))
);

CREATE INDEX held_out_evaluations_workspace_dataset_idx
  ON application.held_out_evaluations (workspace_id, dataset_id, created_at);

CREATE INDEX evaluation_results_workspace_evaluation_idx
  ON application.evaluation_results (workspace_id, evaluation_id);

ALTER TABLE application.held_out_evaluations ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.held_out_evaluations FORCE ROW LEVEL SECURITY;
CREATE POLICY held_out_evaluations_workspace_scope ON application.held_out_evaluations
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);

ALTER TABLE application.evaluation_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.evaluation_results FORCE ROW LEVEL SECURITY;
CREATE POLICY evaluation_results_workspace_scope ON application.evaluation_results
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);
