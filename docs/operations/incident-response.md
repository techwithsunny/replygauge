# Incident-response runbook

## Severity

- **SEV-1:** suspected PII/secret disclosure, cross-workspace access, missed raw deletion deadline,
  uncontrolled spend, destructive corruption, or complete public outage.
- **SEV-2:** repeated workflow/provider failure, growing dead letters, partial deletion failure, or a
  material feature unavailable with a safe fallback.
- **SEV-3:** isolated degraded behavior without private-data, deletion, authorization, or cost impact.

## First 15 minutes

1. Name an incident lead and record environment, safe symptom, first-observed time, and deploy SHA.
2. Activate the public-sample kill switch for spend/abuse uncertainty. Disable uploads for any privacy,
   authorization, email, storage, or deletion uncertainty.
3. Preserve content-free audit records, aggregate metrics, deploy metadata, and provider status. Do
   not copy ticket text, prompts, replies, filenames, signed URLs, tokens, or raw provider errors.
4. Check the dashboard in this order: overdue raw objects, deletion failures, cost mismatches, dead
   letters, active runs, model errors, HTTP errors/latency.
5. Follow the rollback runbook when the incident correlates with a release. Follow the provider
   outage runbook when a dependency is failing independently.

## Privacy/deletion response

Revoke affected credentials, block new ingestion, keep the retention worker available, and enumerate
obligations by opaque identifier only. Complete primary deletion first. Determine whether telemetry,
exports, provider retention, or backups are affected and use the published seven-day backup-erasure
statement. Owner approval is required before notifying users or external parties.

## Cost response

Disable the public sample and production model adapter, cancel new expensive work, preserve settled
usage records, and reconcile provider usage against reservations. Never raise budgets during an
incident. Re-enable only with a documented cause and a lower-risk limit.

## Closeout

Require containment, zero overdue deletion/cost mismatch gauges, passing smoke, a named corrective
action, and owner sign-off. Publish only a redacted summary appropriate to the incident's audience.
