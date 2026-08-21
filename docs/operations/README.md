# ResolveLab operations

These runbooks turn WP-7.4's deployment controls into repeatable operator actions. They never grant
authority to create an account, resource, paid plan, domain, provider key, or deployment. Obtain owner
approval with a current cost estimate first.

| Runbook                                   | Use                                                          |
| ----------------------------------------- | ------------------------------------------------------------ |
| [Deployment](deployment.md)               | Prepare, migrate, deploy, verify, and record a release       |
| [Rollback](rollback.md)                   | Stop impact and return application code/configuration safely |
| [Backup and restore](backup-restore.md)   | Prove local restore and conduct managed recovery drills      |
| [Incident response](incident-response.md) | Triage privacy, deletion, reliability, and cost incidents    |
| [Provider outage](provider-outage.md)     | Degrade safely when a cloud or model dependency fails        |

Operational source files live under `infra/deployment`, `infra/observability`,
`infra/otel-collector`, and `infra/postgres`. Every runbook action uses synthetic identifiers and
aggregate evidence only; do not paste ticket text, prompts, object keys, signed URLs, emails, or
provider responses into issues, chat, screenshots, or telemetry.
