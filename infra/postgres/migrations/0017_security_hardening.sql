ALTER TABLE application.audit_events
  ADD CONSTRAINT audit_events_event_type_format
    CHECK (event_type ~ '^[a-z][a-z0-9_.]{0,119}$'),
  ADD CONSTRAINT audit_events_actor_is_bounded
    CHECK (
      char_length(actor_user_id) BETWEEN 1 AND 160
      AND actor_user_id !~ '[[:cntrl:]]'
    ),
  ADD CONSTRAINT audit_events_evidence_is_object
    CHECK (jsonb_typeof(evidence_json) = 'object'),
  ADD CONSTRAINT audit_events_evidence_excludes_private_fields
    CHECK (
      NOT (
        evidence_json ?| ARRAY[
          'body',
          'subject',
          'ticket_text',
          'raw_text',
          'prompt',
          'response',
          'secret',
          'pii',
          'file_name',
          'filename'
        ]
      )
    );

CREATE INDEX audit_events_workspace_type_created_idx
  ON application.audit_events (workspace_id, event_type, created_at DESC);

COMMENT ON TABLE application.audit_events IS
  'Workspace-scoped, append-only security evidence. Never store ticket text, filenames, prompts, PII, or secrets.';
