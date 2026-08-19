ALTER TABLE application.evaluation_runs
  ADD COLUMN configuration_json jsonb NOT NULL DEFAULT '{}'::jsonb,
  ADD COLUMN split_seed integer,
  ADD COLUMN code_revision text,
  ADD COLUMN budget_limit_usd numeric(12, 6) NOT NULL DEFAULT 1.000000
    CHECK (budget_limit_usd >= 0),
  ADD COLUMN cost_used_usd numeric(12, 6) NOT NULL DEFAULT 0.000000
    CHECK (cost_used_usd >= 0),
  ADD COLUMN started_at timestamptz,
  ADD COLUMN completed_at timestamptz,
  ADD COLUMN cancelled_at timestamptz,
  ADD COLUMN warning_count integer NOT NULL DEFAULT 0 CHECK (warning_count >= 0),
  ADD COLUMN failure_code text CHECK (failure_code ~ '^[a-z][a-z0-9_]{0,119}$');

CREATE TABLE application.workspace_quota_policies (
  workspace_id uuid PRIMARY KEY REFERENCES application.workspaces(id) ON DELETE CASCADE,
  daily_cost_limit_usd numeric(12, 6) NOT NULL DEFAULT 5.000000
    CHECK (daily_cost_limit_usd >= 0),
  maximum_concurrent_runs integer NOT NULL DEFAULT 3
    CHECK (maximum_concurrent_runs BETWEEN 1 AND 20),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE application.budget_reservations (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  run_id uuid NOT NULL,
  request_fingerprint text NOT NULL CHECK (request_fingerprint ~ '^[a-f0-9]{64}$'),
  reserved_cost_usd numeric(12, 6) NOT NULL CHECK (reserved_cost_usd >= 0),
  actual_cost_usd numeric(12, 6) CHECK (actual_cost_usd >= 0),
  status text NOT NULL CHECK (status IN ('reserved', 'settled', 'released')),
  created_at timestamptz NOT NULL DEFAULT now(),
  settled_at timestamptz,
  UNIQUE (workspace_id, request_fingerprint),
  CHECK ((status = 'settled') = (actual_cost_usd IS NOT NULL))
);

CREATE INDEX budget_reservations_workspace_run_idx
  ON application.budget_reservations (workspace_id, run_id, created_at);
CREATE INDEX budget_reservations_workspace_day_idx
  ON application.budget_reservations (workspace_id, created_at, status);

CREATE TABLE application.sample_run_cache (
  cache_key text PRIMARY KEY CHECK (cache_key ~ '^[a-f0-9]{64}$'),
  report_json jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  CHECK (expires_at > created_at)
);

CREATE INDEX sample_run_cache_expiry_idx ON application.sample_run_cache (expires_at);

CREATE TABLE application.request_rate_limit_buckets (
  identity_hash text NOT NULL CHECK (identity_hash ~ '^[a-f0-9]{64}$'),
  action text NOT NULL CHECK (action ~ '^[a-z][a-z0-9_]{0,79}$'),
  window_started_at timestamptz NOT NULL,
  request_count integer NOT NULL CHECK (request_count >= 1),
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (identity_hash, action, window_started_at)
);

CREATE INDEX request_rate_limit_expiry_idx
  ON application.request_rate_limit_buckets (window_started_at);

ALTER TABLE application.workspace_quota_policies ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.workspace_quota_policies FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_quota_policies_workspace_scope
  ON application.workspace_quota_policies
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);

ALTER TABLE application.budget_reservations ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.budget_reservations FORCE ROW LEVEL SECURITY;
CREATE POLICY budget_reservations_workspace_scope ON application.budget_reservations
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);

COMMENT ON TABLE application.sample_run_cache IS
  'Aggregate-only deterministic sample reports; never private upload data.';
COMMENT ON COLUMN application.request_rate_limit_buckets.identity_hash IS
  'One-way salted hash; raw IP addresses and user identifiers are never stored.';
