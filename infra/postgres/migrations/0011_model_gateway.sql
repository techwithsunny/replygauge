CREATE TABLE application.prompt_versions (
  id uuid PRIMARY KEY,
  purpose text NOT NULL,
  semantic_version text NOT NULL,
  template text NOT NULL,
  schema_json jsonb NOT NULL,
  content_hash text NOT NULL CHECK (content_hash ~ '^[a-f0-9]{64}$'),
  change_note text NOT NULL,
  supersedes_id uuid REFERENCES application.prompt_versions(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (purpose, semantic_version),
  UNIQUE (content_hash)
);

CREATE TABLE application.model_calls (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  run_id uuid NOT NULL,
  activity_id text NOT NULL,
  operation text NOT NULL,
  request_fingerprint text NOT NULL CHECK (request_fingerprint ~ '^[a-f0-9]{64}$'),
  provider text NOT NULL,
  model text NOT NULL,
  configuration_id text NOT NULL,
  prompt_version_id uuid NOT NULL REFERENCES application.prompt_versions(id),
  input_tokens integer NOT NULL CHECK (input_tokens >= 0),
  output_tokens integer NOT NULL CHECK (output_tokens >= 0),
  cost_usd numeric(12, 6) NOT NULL CHECK (cost_usd >= 0),
  latency_ms integer NOT NULL CHECK (latency_ms >= 0),
  attempts integer NOT NULL CHECK (attempts BETWEEN 1 AND 2),
  repaired boolean NOT NULL,
  status text NOT NULL CHECK (status IN ('succeeded', 'failed', 'blocked')),
  result_json jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (workspace_id, request_fingerprint)
);

CREATE INDEX model_calls_workspace_run_idx
  ON application.model_calls (workspace_id, run_id, created_at);

ALTER TABLE application.model_calls ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.model_calls FORCE ROW LEVEL SECURITY;
CREATE POLICY model_calls_workspace_scope ON application.model_calls
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);
