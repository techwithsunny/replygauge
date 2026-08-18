ALTER TABLE application.datasets
  ADD COLUMN raw_object_key text,
  ADD COLUMN declared_size_bytes bigint,
  ADD COLUMN observed_size_bytes bigint,
  ADD COLUMN content_type text,
  ADD COLUMN content_hash text,
  ADD COLUMN row_count integer,
  ADD COLUMN column_count integer,
  ADD COLUMN schema_version text,
  ADD COLUMN raw_delete_due_at timestamptz,
  ADD COLUMN raw_deleted_at timestamptz,
  ADD COLUMN retention_delete_due_at timestamptz,
  ADD COLUMN privacy_status text NOT NULL DEFAULT 'pending',
  ADD COLUMN validation_status text NOT NULL DEFAULT 'pending',
  ADD COLUMN mapping_json jsonb NOT NULL DEFAULT '{}'::jsonb,
  ADD COLUMN validation_report_json jsonb,
  ADD CONSTRAINT datasets_raw_object_key_unique UNIQUE (raw_object_key),
  ADD CONSTRAINT datasets_declared_size_bounds
    CHECK (declared_size_bytes IS NULL OR declared_size_bytes BETWEEN 1 AND 10485760),
  ADD CONSTRAINT datasets_observed_size_bounds
    CHECK (observed_size_bytes IS NULL OR observed_size_bytes BETWEEN 1 AND 10485760),
  ADD CONSTRAINT datasets_content_type_csv
    CHECK (content_type IS NULL OR content_type = 'text/csv'),
  ADD CONSTRAINT datasets_content_hash_sha256
    CHECK (content_hash IS NULL OR content_hash ~ '^[a-f0-9]{64}$'),
  ADD CONSTRAINT datasets_row_count_bounds
    CHECK (row_count IS NULL OR row_count BETWEEN 0 AND 5000),
  ADD CONSTRAINT datasets_column_count_bounds
    CHECK (column_count IS NULL OR column_count BETWEEN 1 AND 50),
  ADD CONSTRAINT datasets_privacy_status_valid
    CHECK (
      privacy_status IN (
        'not_required',
        'pending',
        'scanning',
        'awaiting_approval',
        'approved',
        'rejected',
        'deleting',
        'deleted'
      )
    ),
  ADD CONSTRAINT datasets_validation_status_valid
    CHECK (validation_status IN ('pending', 'valid', 'invalid')),
  ADD CONSTRAINT datasets_upload_has_cleanup_obligation
    CHECK (
      source_type <> 'upload'
      OR (raw_object_key IS NOT NULL AND raw_delete_due_at IS NOT NULL)
    );

CREATE INDEX datasets_raw_delete_due_idx
  ON application.datasets (raw_delete_due_at)
  WHERE raw_deleted_at IS NULL AND deleted_at IS NULL;

CREATE INDEX datasets_retention_delete_due_idx
  ON application.datasets (retention_delete_due_at)
  WHERE deleted_at IS NULL;
