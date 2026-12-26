# Backup and restore runbook

## Policy

Production backups include `resolvelab`, `temporal`, and `temporal_visibility`. Archives are created in
a root-only temporary directory, streamed with server-side encryption to a separate private bucket,
and removed locally even on failure. The transfer prunes objects older than seven days; the bucket
lifecycle must independently enforce the same limit. Never log, attach, or inspect row contents.

## Schedule and proof

Install a root systemd timer (or equivalent) to run daily:

```bash
RESOLVELAB_PRODUCTION_ENV_FILE=/etc/resolvelab/production.env \
  /opt/resolvelab/infra/postgres/backup-production.sh
```

Run the existing local synthetic proof with `pnpm run test:recovery`. After production exists, run a
monthly drill using an exact private backup key:

```bash
RESOLVELAB_PRODUCTION_ENV_FILE=/etc/resolvelab/production.env \
  /opt/resolvelab/infra/postgres/restore-production-drill.sh database/<timestamp>.tar.gz
```

The production drill restores all three archives into explicitly named disposable databases, checks
application migration evidence and Temporal tables, then drops them. It never changes live databases.
Record only timestamp, duration, aggregate checks, and pass/fail.

## Recovery

Declare an incident, stop new uploads/runs, preserve deletion obligations, and restore into new
isolated databases—not over live databases. Verify migrations, pgvector, Temporal state, aggregate
counts, and deletion audit continuity. Replay tombstones/deadlines that became due after the backup,
rotate database credentials, deploy the compatible recorded commit, run smoke, and observe before DNS
or traffic changes.

A restored database can hold consent to Claude that was withdrawn after the backup, and it has forgotten
what was spent since. So bring it up with Claude off (`RESOLVELAB_MODEL_PROVIDER=deterministic`), clear
`ai_consent_version`, `ai_consent_at`, and `ai_consent_by` on every dataset so owners are asked again, and
switch Claude back on after the next midnight UTC, when a new daily limit starts.

A single-VPS failure has no automatic failover; the recovery-time target is four
hours and the recovery-point target is the last daily archive (up to 24 hours).
