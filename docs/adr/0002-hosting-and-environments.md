# ADR-0002: Hosting targets and environment isolation

- Status: Accepted
- Date: 2026-08-17
- Scope: WP-0.2; provisioning is deferred to WP-7.4

## Context

ResolveLab needs a reproducible account-free local environment now and a credible production topology later. The web application benefits from edge delivery and preview deployments, while the API and evaluation worker require long-running Python processes. Private uploaded data must not leak into previews or shared test environments. Cross-region traffic would increase latency and complicate the retention promise.

The named services are targets, not authority to create accounts, enable paid plans, buy a domain, or deploy anything.

## Decision

Use four isolated environment classes:

| Environment     | Data and purpose                                                                                               | Infrastructure                                                                                                 |
| --------------- | -------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| Local           | Synthetic data only until M2 privacy controls exist                                                            | Docker Compose: web, API, worker, PostgreSQL/pgvector, Temporal dev server, MinIO, and OpenTelemetry Collector |
| CI              | Ephemeral synthetic fixtures only; no production credentials                                                   | GitHub-hosted runners and service containers                                                                   |
| Preview/staging | Synthetic fixtures by default; uploads disabled until a separately reviewed private staging environment exists | Vercel preview, Render services, and isolated non-production data stores and secrets                           |
| Production      | Authenticated private data under the published retention policy                                                | The production targets below, provisioned only after approval in WP-7.4                                        |

The preferred production topology is:

- GitHub Actions for CI/CD;
- Vercel for the Next.js application, with server execution in `fra1` where supported;
- Render Frankfurt for FastAPI and the continuously running Python worker;
- Neon PostgreSQL with pgvector in AWS Frankfurt (`eu-central-1`);
- Cloudflare R2 with the immutable EU jurisdiction for private objects;
- Temporal Cloud in AWS Frankfurt (`aws-eu-central-1`);
- Grafana Cloud in an EU stack, receiving OTLP through the collector;
- Cloudflare DNS and a product-owned domain;
- an external model API only through ADR-0003's internal gateway.

Each non-local environment uses separate databases or branches, object buckets, signing keys, Temporal namespaces, telemetry credentials, and model budgets. Production data and credentials are never copied into CI, previews, screenshots, or developer machines. A deployment cost and data-processing review is mandatory before any resource is created. Temporal Cloud currently has a meaningful monthly minimum, so it is an explicit approval item rather than an assumed free dependency.

## Consequences

### Positive

- Public web delivery, Python services, state, objects, workflows, and telemetry each use a service suited to their workload.
- Keeping stateful services in Frankfurt/EU reduces cross-region latency and makes the product's data-location statement understandable.
- Local and CI workflows remain free of cloud accounts and private data.
- Component boundaries remain portable: PostgreSQL, S3, OTLP, and Temporal use standard interfaces.

### Costs and risks

- Several vendors increase operational coordination, secret management, incident diagnosis, and recurring cost.
- Cross-provider private networking is unavailable, so API-to-database, API-to-object-store, and worker-to-Temporal traffic must use encrypted public endpoints and strict allowlists where offered.
- Product previews cannot safely exercise private uploads until complete environment isolation and deletion controls are verified.
- Region names, plan features, prices, and free tiers may change before WP-7.4.

## Alternatives considered

- **Consolidate web, API, and worker on Render:** fewer vendors and potentially lower cost, but weaker frontend preview and edge-delivery ergonomics. This is the leading cost-reduction alternative for the deployment review.
- **Fly.io or Railway:** flexible application hosting, but would introduce a different operational and billing surface without a current product requirement.
- **AWS-native stack:** offers comprehensive controls but adds disproportionate account, networking, and infrastructure complexity for a public-beta portfolio product.
- **Self-host Temporal in production:** avoids Temporal Cloud's minimum spend but transfers availability, upgrades, persistence, and recovery to a one-person project.
- **LocalStack or SeaweedFS for local S3 behavior:** both are maintained alternatives, but add a broader emulation/licensing or storage-operational surface than the current health-and-bucket test needs. Keep the pinned local MinIO adapter until WP-2.2 defines the exact object operations, then compare those operations against a maintained replacement.
- **US-first deployment:** rejected because it would increase stateful cross-region traffic and weaken the initial data-location story.

## Specification alignment

This refines the technology targets in [section 10](../spec.md#10-recommended-architecture) and the environment sequencing in the [roadmap](../roadmap.md). MinIO remains a local S3-compatible test adapter; Cloudflare R2 is the production target. No external resource has been created, and there is no specification deviation.

## Revisit trigger

Re-evaluate all providers immediately before WP-7.4 using current prices, region support, data-processing terms, service limits, and expected traffic. Revisit sooner if a target removes its EU region or required feature, Temporal Cloud's minimum is not approved, cross-provider latency breaches the M4 baseline, or a simpler topology reduces cost without weakening privacy or recoverability.

## References

- [Vercel function regions](https://vercel.com/docs/functions/configuring-functions/region)
- [Render regions](https://render.com/docs/regions)
- [Render background workers](https://render.com/docs/background-workers)
- [Neon projects and branches](https://neon.com/docs/manage/projects)
- [Cloudflare R2 data location](https://developers.cloudflare.com/r2/reference/data-location/)
- [Temporal Cloud regions](https://docs.temporal.io/cloud/regions)
- [Temporal Cloud pricing](https://temporal.io/pricing)
