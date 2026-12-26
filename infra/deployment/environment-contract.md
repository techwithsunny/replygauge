# Deployment environment contract

This is a variable and isolation contract, never a credential file. The populated production file
lives only at `/etc/resolvelab/production.env`, is root-owned with mode `0600`, and is not copied into
GitHub, chat, screenshots, logs, or backups. Start from `hostinger.env.example`.

## Environment isolation

| Boundary    | Disposable staging                                   | Production                                    |
| ----------- | ---------------------------------------------------- | --------------------------------------------- |
| Compute     | Local/CI Compose project `resolvelab-resource-smoke` | Dedicated EU Hostinger VPS; never the n8n VPS |
| Data        | Synthetic-only disposable volumes                    | Persistent private PostgreSQL volume          |
| Objects     | Disposable local MinIO bucket                        | Private external S3-compatible bucket         |
| Workflows   | Self-hosted Temporal, disposable namespace           | Self-hosted Temporal, `resolvelab-production` |
| Telemetry   | Local debug exporter                                 | Grafana Cloud free tier via private Collector |
| Credentials | Fixed smoke-only values                              | Unique root-owned secrets                     |

Production data, credentials, backups, traces, and volumes never enter staging, CI, or local fixtures.

## Required groups

- **Public edge:** exact `RESOLVELAB_DOMAIN` and TLS contact email. DNS must expose only ports 80/443.
- **Database/auth:** URL-safe PostgreSQL password, internal database URLs, Better Auth secret, distinct
  telemetry and rate-limit salts.
- **Objects:** exact HTTPS endpoint, approved EU region, private bucket, bucket-scoped key, browser
  origin, and lifecycle policy. The provider must pass the tested presigned PUT and exact-origin CORS
  contract before private uploads are enabled.
- **Backups:** a different private EU-region bucket and backup-only credential, server-side
  encryption, and seven-day lifecycle. Application containers do not receive this credential.
- **Telemetry:** Grafana OTLP endpoint, instance ID, and write-only key held only by the Collector.
- **Launch events:** aggregate-only API admission defaults to 30 events per client hash per minute;
  no raw address, visitor profile, or event row is retained.
- **Feature gates:** `RESOLVELAB_PUBLIC_SAMPLE_ENABLED=false` for initial deployment. Email and model
  credentials stay absent until separately approved.
- **Claude drafts (optional):** off unless `RESOLVELAB_MODEL_PROVIDER=anthropic`. The API then refuses
  to start without `RESOLVELAB_ANTHROPIC_API_KEY` and `RESOLVELAB_MODEL_SITE_DAILY_LIMIT_USD`, the most
  the whole site may spend per UTC day (above 0, at most 100). Only the API container receives them.
  With them on, a dataset is still sent only after its owner ticks the box.

## Cost and provisioning gate

No resource is authorized by this document. Immediately before provisioning, show the owner:

1. the separate KVM 2 checkout and renewal price;
2. expected S3 request/storage/transfer cost at the portfolio limit;
3. domain purchase or renewal price;
4. confirmation that Grafana remains on its free tier; and
5. projected total recurring cost, which must stay within USD 20–22 unless the owner changes it.

The production purchase is blocked until the full synthetic resource smoke passes. Model API and
email delivery remain separate approval gates and are excluded from the baseline.
