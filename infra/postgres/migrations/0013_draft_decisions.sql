CREATE TABLE application.draft_decisions (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  dataset_id uuid NOT NULL REFERENCES application.datasets(id) ON DELETE CASCADE,
  category_id uuid NOT NULL REFERENCES application.categories(id) ON DELETE CASCADE,
  ticket_id uuid NOT NULL REFERENCES application.tickets(id) ON DELETE CASCADE,
  evidence_pack_id uuid NOT NULL REFERENCES application.evidence_packs(id) ON DELETE CASCADE,
  model_call_id uuid NOT NULL REFERENCES application.model_calls(id) ON DELETE RESTRICT,
  decision_policy_version text NOT NULL,
  decision text NOT NULL CHECK (
    decision IN ('draft_ready', 'needs_human_review', 'insufficient_evidence')
  ),
  result_json jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX draft_decisions_workspace_dataset_idx
  ON application.draft_decisions (workspace_id, dataset_id, category_id, created_at);

ALTER TABLE application.draft_decisions ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.draft_decisions FORCE ROW LEVEL SECURITY;
CREATE POLICY draft_decisions_workspace_scope ON application.draft_decisions
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);
