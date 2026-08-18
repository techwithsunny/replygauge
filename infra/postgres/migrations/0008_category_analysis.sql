ALTER TABLE application.tickets
  ADD COLUMN historical_category text,
  ADD COLUMN split text NOT NULL DEFAULT 'unassigned',
  ADD COLUMN discovered_category_id uuid,
  ADD CONSTRAINT tickets_split_valid
    CHECK (split IN ('unassigned', 'train', 'validation', 'test'));

CREATE TABLE application.embedding_cache (
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  dataset_id uuid NOT NULL REFERENCES application.datasets(id) ON DELETE CASCADE,
  text_hash text NOT NULL CHECK (text_hash ~ '^[a-f0-9]{64}$'),
  provider_version text NOT NULL,
  embedding vector(256) NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (dataset_id, text_hash, provider_version)
);

CREATE INDEX embedding_cache_workspace_dataset_idx
  ON application.embedding_cache (workspace_id, dataset_id);

CREATE TABLE application.category_analyses (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  dataset_id uuid NOT NULL REFERENCES application.datasets(id) ON DELETE CASCADE,
  dataset_hash text NOT NULL CHECK (dataset_hash ~ '^[a-f0-9]{64}$'),
  split_seed integer NOT NULL CHECK (split_seed >= 0),
  pipeline_version text NOT NULL,
  embedding_version text NOT NULL,
  naming_version text NOT NULL,
  stability_score double precision NOT NULL CHECK (stability_score BETWEEN -1 AND 1),
  result_json jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (dataset_id, split_seed, pipeline_version, embedding_version, naming_version)
);

CREATE INDEX category_analyses_workspace_dataset_idx
  ON application.category_analyses (workspace_id, dataset_id);

CREATE TABLE application.categories (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES application.workspaces(id) ON DELETE CASCADE,
  dataset_id uuid NOT NULL REFERENCES application.datasets(id) ON DELETE CASCADE,
  analysis_id uuid NOT NULL REFERENCES application.category_analyses(id) ON DELETE CASCADE,
  category_key text NOT NULL,
  name text NOT NULL,
  disposition text NOT NULL CHECK (disposition IN ('stable', 'human_review')),
  ticket_count integer NOT NULL CHECK (ticket_count >= 0),
  train_count integer NOT NULL CHECK (train_count >= 0),
  validation_count integer NOT NULL CHECK (validation_count >= 0),
  test_count integer NOT NULL CHECK (test_count >= 0),
  stability_score double precision NOT NULL CHECK (stability_score BETWEEN -1 AND 1),
  historical_labels_json jsonb NOT NULL DEFAULT '[]'::jsonb,
  representative_ticket_ids uuid[] NOT NULL DEFAULT '{}'::uuid[],
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (analysis_id, category_key)
);

ALTER TABLE application.tickets
  ADD CONSTRAINT tickets_discovered_category_fk
    FOREIGN KEY (discovered_category_id) REFERENCES application.categories(id) ON DELETE SET NULL;

ALTER TABLE application.embedding_cache ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.embedding_cache FORCE ROW LEVEL SECURITY;
CREATE POLICY embedding_cache_workspace_scope ON application.embedding_cache
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);

ALTER TABLE application.category_analyses ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.category_analyses FORCE ROW LEVEL SECURITY;
CREATE POLICY category_analyses_workspace_scope ON application.category_analyses
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);

ALTER TABLE application.categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE application.categories FORCE ROW LEVEL SECURITY;
CREATE POLICY categories_workspace_scope ON application.categories
  USING (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = nullif(current_setting('resolvelab.workspace_id', true), '')::uuid);
