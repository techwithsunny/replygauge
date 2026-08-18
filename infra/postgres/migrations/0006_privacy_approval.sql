ALTER TABLE application.datasets
  ADD COLUMN privacy_scan_mapping_hash text,
  ADD COLUMN privacy_approved_at timestamptz,
  ADD COLUMN privacy_approved_by text,
  ADD COLUMN privacy_approved_dataset_hash text,
  ADD COLUMN privacy_approved_mapping_hash text,
  ADD CONSTRAINT datasets_privacy_scan_mapping_hash_sha256
    CHECK (privacy_scan_mapping_hash IS NULL OR privacy_scan_mapping_hash ~ '^[a-f0-9]{64}$'),
  ADD CONSTRAINT datasets_privacy_approval_hashes_sha256
    CHECK (
      (privacy_approved_dataset_hash IS NULL OR privacy_approved_dataset_hash ~ '^[a-f0-9]{64}$')
      AND (privacy_approved_mapping_hash IS NULL OR privacy_approved_mapping_hash ~ '^[a-f0-9]{64}$')
    ),
  ADD CONSTRAINT datasets_approved_has_evidence
    CHECK (
      privacy_status <> 'approved'
      OR (
        privacy_approved_at IS NOT NULL
        AND privacy_approved_by IS NOT NULL
        AND privacy_approved_dataset_hash IS NOT NULL
        AND privacy_approved_mapping_hash IS NOT NULL
        AND redaction_version IS NOT NULL
      )
    );

CREATE TABLE application.audit_events (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  dataset_id uuid REFERENCES application.datasets(id) ON DELETE CASCADE,
  actor_user_id text NOT NULL,
  event_type text NOT NULL,
  evidence_json jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX audit_events_workspace_created_idx
  ON application.audit_events (workspace_id, created_at DESC);

ALTER TABLE application.audit_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.audit_events FORCE ROW LEVEL SECURITY;

CREATE POLICY audit_events_workspace_scope ON application.audit_events
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);
