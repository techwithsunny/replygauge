ALTER TABLE application.datasets
  ADD COLUMN deletion_requested_at timestamptz,
  ADD COLUMN deletion_completed_at timestamptz,
  ADD COLUMN deletion_attempts integer NOT NULL DEFAULT 0,
  ADD COLUMN deletion_last_error_code text,
  ADD COLUMN raw_overdue_alerted_at timestamptz,
  ADD CONSTRAINT datasets_deletion_attempts_non_negative CHECK (deletion_attempts >= 0);

CREATE INDEX datasets_deletion_retry_idx
  ON application.datasets (raw_delete_due_at, deletion_attempts)
  WHERE raw_deleted_at IS NULL AND deleted_at IS NULL;

CREATE INDEX datasets_redacted_expiry_idx
  ON application.datasets (retention_delete_due_at)
  WHERE retention_delete_due_at IS NOT NULL AND deleted_at IS NULL;
