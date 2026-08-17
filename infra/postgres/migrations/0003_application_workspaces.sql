CREATE SCHEMA IF NOT EXISTS application;

CREATE TABLE application.workspaces (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 120),
  owner_user_id text NOT NULL UNIQUE REFERENCES auth."user" ("id") ON DELETE CASCADE,
  created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE application.datasets (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id uuid NOT NULL REFERENCES application.workspaces (id) ON DELETE CASCADE,
  name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 160),
  source_type text NOT NULL CHECK (source_type IN ('synthetic', 'upload')),
  created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
  deleted_at timestamptz
);

CREATE INDEX datasets_workspace_id_idx ON application.datasets (workspace_id);

CREATE TABLE application.evaluation_runs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id uuid NOT NULL REFERENCES application.workspaces (id) ON DELETE CASCADE,
  dataset_id uuid NOT NULL REFERENCES application.datasets (id) ON DELETE CASCADE,
  status text NOT NULL CHECK (status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')),
  created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX evaluation_runs_workspace_id_idx
  ON application.evaluation_runs (workspace_id);
CREATE INDEX evaluation_runs_dataset_id_idx
  ON application.evaluation_runs (dataset_id);

ALTER TABLE application.datasets ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.datasets FORCE ROW LEVEL SECURITY;
CREATE POLICY datasets_workspace_isolation ON application.datasets
  USING (workspace_id = NULLIF(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = NULLIF(current_setting('resolvelab.workspace_id', true), '')::uuid);

ALTER TABLE application.evaluation_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.evaluation_runs FORCE ROW LEVEL SECURITY;
CREATE POLICY evaluation_runs_workspace_isolation ON application.evaluation_runs
  USING (workspace_id = NULLIF(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = NULLIF(current_setting('resolvelab.workspace_id', true), '')::uuid);
