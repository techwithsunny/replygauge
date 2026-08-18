ALTER TABLE application.datasets
  ADD COLUMN redaction_version text,
  ADD COLUMN privacy_report_json jsonb,
  ADD COLUMN privacy_scanned_at timestamptz;

CREATE TABLE application.tickets (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  dataset_id uuid NOT NULL REFERENCES application.datasets(id) ON DELETE CASCADE,
  source_ticket_id text,
  subject text,
  body text NOT NULL,
  agent_reply text,
  resolution_text text,
  metadata_json jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (dataset_id, id)
);

CREATE INDEX tickets_workspace_dataset_idx
  ON application.tickets (workspace_id, dataset_id);

ALTER TABLE application.tickets ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.tickets FORCE ROW LEVEL SECURITY;

CREATE POLICY tickets_workspace_scope ON application.tickets
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);
