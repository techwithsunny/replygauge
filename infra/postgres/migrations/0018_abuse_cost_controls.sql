CREATE OR REPLACE FUNCTION application.enforce_concurrent_run_limit()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
  active_run_count integer;
  concurrent_run_limit integer;
BEGIN
  IF NEW.status NOT IN ('queued', 'running') THEN
    RETURN NEW;
  END IF;
  IF TG_OP = 'UPDATE' AND OLD.status IN ('queued', 'running') THEN
    RETURN NEW;
  END IF;

  PERFORM pg_advisory_xact_lock(hashtextextended(NEW.workspace_id::text, 7));

  SELECT COALESCE(
    (
      SELECT maximum_concurrent_runs
      FROM application.workspace_quota_policies
      WHERE workspace_id = NEW.workspace_id
    ),
    3
  )
  INTO concurrent_run_limit;

  SELECT count(*)
  INTO active_run_count
  FROM application.evaluation_runs
  WHERE workspace_id = NEW.workspace_id
    AND id <> NEW.id
    AND status IN ('queued', 'running');

  IF active_run_count >= concurrent_run_limit THEN
    RAISE EXCEPTION USING
      ERRCODE = 'P0001',
      MESSAGE = 'workspace_concurrent_run_limit_exceeded';
  END IF;

  RETURN NEW;
END;
$$;

CREATE TRIGGER evaluation_runs_concurrent_limit
BEFORE INSERT OR UPDATE OF status ON application.evaluation_runs
FOR EACH ROW
EXECUTE FUNCTION application.enforce_concurrent_run_limit();

COMMENT ON FUNCTION application.enforce_concurrent_run_limit() IS
  'Atomically rejects entry into queued/running when a workspace reaches its configured cap.';
