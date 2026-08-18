ALTER TABLE application.evaluation_runs
  DROP CONSTRAINT evaluation_runs_status_check;

ALTER TABLE application.evaluation_runs
  ADD CONSTRAINT evaluation_runs_status_check CHECK (
    status IN (
      'queued',
      'running',
      'succeeded',
      'completed_with_warnings',
      'failed',
      'cancelled'
    )
  );

CREATE TABLE application.activity_executions (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  run_id uuid NOT NULL REFERENCES application.evaluation_runs(id) ON DELETE CASCADE,
  activity_name text NOT NULL CHECK (activity_name ~ '^[a-z][a-z0-9_]{0,119}$'),
  input_hash text NOT NULL CHECK (input_hash ~ '^[a-f0-9]{64}$'),
  implementation_version text NOT NULL CHECK (char_length(implementation_version) BETWEEN 1 AND 40),
  idempotency_key text NOT NULL CHECK (idempotency_key ~ '^[a-f0-9]{64}$'),
  status text NOT NULL CHECK (status IN ('pending', 'running', 'succeeded', 'failed')),
  result_id text CHECK (result_id ~ '^[a-f0-9]{64}$'),
  attempt_count integer NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
  lease_expires_at timestamptz,
  last_error_class text CHECK (last_error_class ~ '^[A-Za-z][A-Za-z0-9_]{0,119}$'),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  completed_at timestamptz,
  UNIQUE (workspace_id, idempotency_key),
  UNIQUE (run_id, activity_name, input_hash, implementation_version),
  CHECK ((status = 'succeeded') = (result_id IS NOT NULL)),
  CHECK ((status = 'running') = (lease_expires_at IS NOT NULL))
);

CREATE INDEX activity_executions_workspace_run_idx
  ON application.activity_executions (workspace_id, run_id, created_at);

CREATE TABLE application.activity_usage_records (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  run_id uuid NOT NULL REFERENCES application.evaluation_runs(id) ON DELETE CASCADE,
  activity_execution_id uuid NOT NULL
    REFERENCES application.activity_executions(id) ON DELETE CASCADE,
  request_fingerprint text NOT NULL CHECK (request_fingerprint ~ '^[a-f0-9]{64}$'),
  provider text NOT NULL CHECK (char_length(provider) BETWEEN 1 AND 80),
  model text NOT NULL CHECK (char_length(model) BETWEEN 1 AND 160),
  configuration_id text NOT NULL CHECK (char_length(configuration_id) BETWEEN 1 AND 160),
  input_tokens integer NOT NULL CHECK (input_tokens >= 0),
  output_tokens integer NOT NULL CHECK (output_tokens >= 0),
  cost_usd numeric(12, 6) NOT NULL CHECK (cost_usd >= 0),
  latency_ms integer NOT NULL CHECK (latency_ms >= 0),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (activity_execution_id),
  UNIQUE (workspace_id, request_fingerprint)
);

CREATE INDEX activity_usage_workspace_run_idx
  ON application.activity_usage_records (workspace_id, run_id, created_at);

CREATE TABLE application.dead_letter_items (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  run_id uuid NOT NULL REFERENCES application.evaluation_runs(id) ON DELETE CASCADE,
  activity_execution_id uuid NOT NULL
    REFERENCES application.activity_executions(id) ON DELETE CASCADE,
  activity_name text NOT NULL CHECK (activity_name ~ '^[a-z][a-z0-9_]{0,119}$'),
  error_class text NOT NULL CHECK (error_class ~ '^[A-Za-z][A-Za-z0-9_]{0,119}$'),
  attempts integer NOT NULL CHECK (attempts >= 1),
  redacted_context_json jsonb NOT NULL,
  status text NOT NULL CHECK (status IN ('open', 'retrying', 'dismissed', 'superseded')),
  resolution_note text CHECK (char_length(resolution_note) <= 1000),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  resolved_at timestamptz,
  UNIQUE (activity_execution_id)
);

CREATE INDEX dead_letter_items_workspace_status_idx
  ON application.dead_letter_items (workspace_id, status, created_at);

CREATE TABLE application.dead_letter_events (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  dead_letter_id uuid NOT NULL REFERENCES application.dead_letter_items(id) ON DELETE CASCADE,
  actor_user_id text,
  action text NOT NULL CHECK (action IN ('created', 'retry', 'dismiss', 'superseded')),
  note text CHECK (char_length(note) <= 1000),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX dead_letter_events_workspace_item_idx
  ON application.dead_letter_events (workspace_id, dead_letter_id, created_at);
CREATE UNIQUE INDEX dead_letter_events_created_once_idx
  ON application.dead_letter_events (dead_letter_id, action)
  WHERE action = 'created';

ALTER TABLE application.activity_executions ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.activity_executions FORCE ROW LEVEL SECURITY;
CREATE POLICY activity_executions_workspace_scope ON application.activity_executions
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);

ALTER TABLE application.activity_usage_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.activity_usage_records FORCE ROW LEVEL SECURITY;
CREATE POLICY activity_usage_records_workspace_scope ON application.activity_usage_records
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);

ALTER TABLE application.dead_letter_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.dead_letter_items FORCE ROW LEVEL SECURITY;
CREATE POLICY dead_letter_items_workspace_scope ON application.dead_letter_items
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);

ALTER TABLE application.dead_letter_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.dead_letter_events FORCE ROW LEVEL SECURITY;
CREATE POLICY dead_letter_events_workspace_scope ON application.dead_letter_events
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);
