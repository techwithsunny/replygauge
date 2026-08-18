CREATE TABLE application.evidence_items (
  id text PRIMARY KEY CHECK (id ~ '^ev_[a-f0-9]{32}$'),
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  dataset_id uuid NOT NULL REFERENCES application.datasets(id) ON DELETE CASCADE,
  category_id uuid NOT NULL REFERENCES application.categories(id) ON DELETE CASCADE,
  source_type text NOT NULL CHECK (source_type IN ('redacted_ticket', 'knowledge_item')),
  source_id_hash text NOT NULL CHECK (source_id_hash ~ '^[a-f0-9]{64}$'),
  content_hash text NOT NULL CHECK (content_hash ~ '^[a-f0-9]{64}$'),
  redacted_content text NOT NULL,
  deleted_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (dataset_id, category_id, source_type, source_id_hash, content_hash)
);

CREATE TABLE application.evidence_packs (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  dataset_id uuid NOT NULL REFERENCES application.datasets(id) ON DELETE CASCADE,
  category_id uuid NOT NULL REFERENCES application.categories(id) ON DELETE CASCADE,
  query_ticket_id uuid NOT NULL REFERENCES application.tickets(id) ON DELETE CASCADE,
  retrieval_version text NOT NULL,
  result_json jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE application.evidence_pack_items (
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  evidence_pack_id uuid NOT NULL REFERENCES application.evidence_packs(id) ON DELETE CASCADE,
  evidence_id text NOT NULL REFERENCES application.evidence_items(id) ON DELETE CASCADE,
  rank integer NOT NULL CHECK (rank > 0),
  relevance_score double precision NOT NULL CHECK (relevance_score BETWEEN 0 AND 1),
  PRIMARY KEY (evidence_pack_id, evidence_id),
  UNIQUE (evidence_pack_id, rank)
);

CREATE INDEX evidence_items_workspace_scope_idx
  ON application.evidence_items (workspace_id, dataset_id, category_id);

CREATE INDEX evidence_packs_workspace_scope_idx
  ON application.evidence_packs (workspace_id, dataset_id, category_id);

ALTER TABLE application.evidence_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.evidence_items FORCE ROW LEVEL SECURITY;
CREATE POLICY evidence_items_workspace_scope ON application.evidence_items
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);

ALTER TABLE application.evidence_packs ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.evidence_packs FORCE ROW LEVEL SECURITY;
CREATE POLICY evidence_packs_workspace_scope ON application.evidence_packs
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);

ALTER TABLE application.evidence_pack_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.evidence_pack_items FORCE ROW LEVEL SECURITY;
CREATE POLICY evidence_pack_items_workspace_scope ON application.evidence_pack_items
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);
