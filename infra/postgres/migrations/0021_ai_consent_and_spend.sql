SET LOCAL lock_timeout = '5s';

-- Permission to send one dataset's redacted text to Anthropic. Empty means nobody agreed, which is
-- where every existing dataset starts: approving the redaction was never permission to send it.
ALTER TABLE application.datasets
  ADD COLUMN ai_consent_version text,
  ADD COLUMN ai_consent_at timestamptz,
  ADD COLUMN ai_consent_by text,
  ADD CONSTRAINT datasets_ai_consent_is_complete
    CHECK (num_nonnulls(ai_consent_version, ai_consent_at, ai_consent_by) IN (0, 3));

-- audit_events was append-only by convention. Consent evidence needs it enforced. Rows removed with
-- their workspace, and rows past the published 365 days, can still go.
CREATE FUNCTION application.keep_audit_events()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  IF TG_OP = 'DELETE' AND OLD.created_at < now() - interval '365 days' THEN
    RETURN OLD;
  END IF;
  RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'audit_events_are_append_only';
END;
$$;

CREATE TRIGGER audit_events_append_only
BEFORE UPDATE OR DELETE ON application.audit_events
FOR EACH ROW
WHEN (pg_trigger_depth() = 0)
EXECUTE FUNCTION application.keep_audit_events();

-- Which dataset a stored answer came from, so deleting the dataset can clear the answer.
ALTER TABLE application.model_calls
  ADD COLUMN dataset_id uuid REFERENCES application.datasets(id) ON DELETE SET NULL;
CREATE INDEX model_calls_dataset_idx ON application.model_calls (dataset_id);

UPDATE application.model_calls AS call
SET dataset_id = run.dataset_id
FROM application.workflow_candidate_runs AS run
WHERE run.id = call.run_id AND run.workspace_id = call.workspace_id;

-- A draft whose run is gone belonged to a dataset that was deleted before this migration.
UPDATE application.model_calls
SET result_json = NULL
WHERE operation = 'evidence_reply' AND dataset_id IS NULL;

CREATE FUNCTION application.clear_deleted_dataset_answers()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  UPDATE application.model_calls
  SET result_json = NULL
  WHERE workspace_id = NEW.workspace_id AND dataset_id = NEW.id AND result_json IS NOT NULL;
  RETURN NULL;
END;
$$;

-- One rule for both ways a dataset ends: the user deletes it, or the retention sweeper does.
CREATE TRIGGER datasets_clear_answers
AFTER UPDATE OF deleted_at ON application.datasets
FOR EACH ROW
WHEN (OLD.deleted_at IS NULL AND NEW.deleted_at IS NOT NULL)
EXECUTE FUNCTION application.clear_deleted_dataset_answers();

-- The ticket a paid call was for, so a call that failed still counts in that ticket's cost.
ALTER TABLE application.budget_reservations
  ADD COLUMN ticket_id uuid REFERENCES application.tickets(id) ON DELETE SET NULL;
CREATE INDEX budget_reservations_ticket_idx
  ON application.budget_reservations (ticket_id) WHERE ticket_id IS NOT NULL;

-- One row per UTC day for the whole site. It holds no workspace, so it needs no row-level security
-- and deleting an account can't lower it.
CREATE TABLE application.model_spend_days (
  day date PRIMARY KEY,
  committed_usd numeric(12, 6) NOT NULL CHECK (committed_usd >= 0)
);

INSERT INTO application.model_spend_days (day, committed_usd)
SELECT (created_at AT TIME ZONE 'UTC')::date,
       sum(CASE WHEN status = 'settled' THEN actual_cost_usd ELSE reserved_cost_usd END)
FROM application.budget_reservations
WHERE status IN ('reserved', 'settled')
GROUP BY 1;

COMMENT ON TABLE application.model_spend_days IS
  'Model spend for the whole site, open reservations included. No workspace, user, or text.';
