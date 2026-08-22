# ADR-0032: Budget deployment and operational release gates

- Status: Accepted
- Date: 2026-08-21
- Scope: WP-7.4; provisioning remains owner-gated

## Context

ReplyGauge needs a credible public portfolio deployment, but the owner set a firm recurring budget of
about USD 20–22 and actively uses an existing Hostinger VPS for n8n. The earlier managed-cloud plan
would have cost about USD 179/month before variable services and was rejected. Sharing the n8n host
would also couple two live systems and leave too little operational headroom.

The application has a stateful Next.js server, private FastAPI API, worker, PostgreSQL/pgvector,
Temporal workflows, S3-compatible private objects, and an OpenTelemetry Collector. It still needs
durable workflows, private service boundaries, tested recovery, and an observable release process.

## Decision

1. Production uses one **dedicated** Hostinger KVM 2-class Ubuntu VPS in an approved EU location only
   after the repository's full synthetic production-topology test passes on 2 vCPU and 8 GiB. The
   active n8n VPS is never changed, shared, restarted, or used for ReplyGauge.
2. Docker Compose runs pinned Caddy, PostgreSQL 17/pgvector, Temporal Server, Collector, web, API, and
   worker containers. Only Caddy publishes ports. Caddy terminates automatic HTTPS; all other service
   traffic stays on private Compose networks.
3. PostgreSQL owns separate `resolvelab`, `temporal`, and `temporal_visibility` databases on one
   encrypted persistent volume. Temporal schemas are prepared explicitly with matching pinned
   `temporalio/admin-tools`; the deprecated production `auto-setup` image is not used.
4. Production objects remain in a private external S3-compatible EU-region bucket. Browser uploads
   use the presigned PUT contract and external staging gate in ADR-0034. A separate backup-only
   credential and EU-region bucket receive encrypted database archives. The script removes objects
   older than seven days in addition to provider lifecycle configuration.
5. Grafana Cloud starts on its free tier through the private Collector. Applications never hold its
   credential. No production model or email provider is enabled in this packet.
6. Staging is an isolated, disposable, synthetic-only Compose project started for release drills. It
   has different volumes and credentials, calls no paid provider, and is destroyed after evidence is
   recorded. Production data is never copied into it.
7. Production releases are manual from an exact clean, approved commit. The script checks the VPS
   floor, builds images, prepares schemas, applies checksum-locked forward migrations, starts services,
   and runs the deterministic synthetic smoke. Auto-deploy remains disabled.
8. Production database backups include application and both Temporal databases. Restore drills use
   disposable `_restore_drill` databases and never overwrite live state. Application rollback uses a
   recorded commit only when it is compatible with the forward-only schema.
9. Before purchase, the owner reviews the actual Hostinger renewal price and confirms total recurring
   cost remains within USD 20–22. No infrastructure file provisions a server, bucket, DNS record, paid
   plan, domain, or external credential.

## Consequences

This design preserves the complete product path at a portfolio-review traffic level and eliminates
the managed Temporal/Render/Neon baseline. It also concentrates production compute and database state
on one VPS. Caddy and Docker restart failed processes, but a VPS or regional outage makes the product
unavailable until recovery. The private external backup is therefore mandatory, as are monthly restore
drills and conservative public limits.

The worker receives the largest resource allowance because privacy analysis is memory intensive. The
runtime caps total 1.95 vCPU and 5.44 GiB, leaving operating-system, Docker, build, backup, and burst
headroom. If the full synthetic test shows swapping, sustained saturation, or unreliable recovery,
KVM 2 is rejected rather than weakening privacy or workflow guarantees.

## Alternatives considered

- **Share the active n8n VPS:** rejected because the owner relies on it and contention, upgrades, or
  incident response could affect both products.
- **Render, Neon, Temporal Cloud and S3:** lower maintenance, but the estimated baseline exceeded the
  approved budget by roughly an order of magnitude.
- **Hostinger plus managed PostgreSQL/Temporal:** safer failure isolation, but still exceeds the budget.
- **Always-on staging:** useful later, but duplicates compute. Disposable synthetic staging exercises
  the release topology without recurring spend or production-data exposure.
- **Host MinIO beside the application:** no storage bill, but puts primary objects and database backups
  in one failure domain. External private S3-compatible storage is retained.

## Specification alignment

This implements [WP-7.4](../roadmap.md#wp-74--deployment-and-operations)'s environment, migration,
rollback, backup/restore, dashboard, alert, smoke, incident, and outage requirements and specification
[sections 17, 18, and 21](../spec.md#17-privacy-security-and-retention). It deliberately replaces
ADR-0002's preferred Vercel/Render/Neon/R2/Temporal Cloud target to meet the owner-approved portfolio
budget while preserving the specified Next.js, FastAPI, PostgreSQL/pgvector, Temporal, S3-compatible
storage, and OpenTelemetry boundaries.

## Revisit trigger

Revisit after measured beta usage, a failed 2 vCPU/8 GiB test, sustained memory above 75%, CPU above
70%, restore time above the documented objective, recurring spend above USD 22, or traffic that needs
multi-host availability. Move PostgreSQL and Temporal to managed services before adding a second app
host if budget permits.

## References

- [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https)
- [Caddy 2.11.4 release](https://github.com/caddyserver/caddy/releases/tag/v2.11.4)
- [Temporal production deployment](https://docs.temporal.io/self-hosted-guide/deployment)
- [Temporal PostgreSQL sample configuration](https://github.com/temporalio/docker-compose)
- [Cloudflare R2 presigned URLs](https://developers.cloudflare.com/r2/api/s3/presigned-urls/)
- [ADR-0034: R2-compatible presigned PUT](0034-r2-compatible-presigned-put.md)
