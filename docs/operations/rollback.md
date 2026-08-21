# Rollback runbook

1. Set `RESOLVELAB_PUBLIC_SAMPLE_ENABLED=false`; disable uploads when privacy, authorization, storage,
   deletion, or data integrity is uncertain. Keep the worker available for due deletion duties.
2. Record only incident ID, environment, current/previous SHA, safe failure class, time, and operator.
3. Confirm the previous SHA is compatible with every applied forward-only migration. Check it out in a
   clean tree and run `deploy-hostinger.sh <previous-full-sha>`; never mix service revisions.
4. Run the HTTPS synthetic smoke and confirm critical gauges recover before reopening traffic.

There are no automatic down migrations. Fix safe schema defects with a new migration. Use backup
recovery only for confirmed destructive corruption and restore into isolated databases first.
