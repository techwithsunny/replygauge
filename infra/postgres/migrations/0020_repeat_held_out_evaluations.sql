SET LOCAL lock_timeout = '5s';

-- An evaluation's id covers its configuration and every decision it scored. This constraint ignored
-- the decisions, so scoring the same configuration again after a new draft decision was rejected.
ALTER TABLE application.held_out_evaluations
  DROP CONSTRAINT held_out_evaluations_generation_id_evaluator_version_config_key;
