# ADR-0006: OpenTelemetry pipeline and telemetry backend

- Status: Accepted
- Date: 2026-08-17
- Scope: WP-0.2; application instrumentation begins in WP-5.4

## Context

ReplyGauge needs correlated traces, metrics, and logs for the web, API, worker, storage, provider calls, budgets, retries, and deletion. Telemetry is a separate trust boundary: raw ticket text, filenames, prompts, evidence excerpts, credentials, and PII must never leave application storage through observability tools. The repository needs a local account-free path and a production backend direction without embedding vendor APIs in application code.

## Decision

1. Applications use OpenTelemetry APIs/SDKs and OTLP. They do not call a telemetry vendor SDK directly.
2. The upstream OpenTelemetry Collector is the only egress point. Local development uses its debug exporter; CI uses in-memory assertions or no exporter; staging and production use separate collectors and credentials.
3. Grafana Cloud is the preferred managed backend for production traces, metrics, and logs, using an EU stack and OTLP/HTTP through the collector. No Grafana account is required before deployment approval.
4. Browser telemetry is sent to an application-controlled endpoint or collector route. Backend credentials are never included in the client bundle.
5. Instrumentation uses an allowlist of low-cardinality attributes: service/environment/version, safe route template, status code, run/workflow/activity identifiers, privacy-safe workspace hash, attempt, result class, model configuration ID, aggregate token/cost values, and latency.
6. Forbidden telemetry fields include raw or redacted ticket text, subjects, filenames, email addresses, evidence excerpts, prompts, model responses, signed URLs, object keys containing user input, cookies, authorization headers, secrets, stack-local connection strings, and raw exception payloads from providers.
7. Sanitization occurs both before span/log creation and in collector processors. CI privacy tests inject synthetic canaries and fail if exported telemetry contains them.
8. User-visible detailed trace projections in application storage follow ADR-0004's seven-day retention. Content-free operational telemetry is retained for at most 14 days by default at public beta, subject to the selected Grafana plan. Telemetry is never the source of truth for deletion or audit completion.
9. During beta, workflow/error/deletion spans are sampled at 100%; routine successful HTTP spans may use parent-based sampling after cardinality and cost are measured. Metrics remain aggregated.

## Consequences

### Positive

- Application instrumentation remains backend-neutral and testable locally.
- A collector can batch, retry, sample, filter, and redact before external export.
- Grafana provides one operational view across signals without putting credentials in applications or the browser.
- Attribute rules are concrete enough for privacy and cardinality tests.

### Costs and risks

- The collector is another production component to configure and monitor.
- Dual sanitization reduces but cannot eliminate risk from incorrectly instrumented code; allowlist tests remain mandatory.
- Fourteen-day operational retention is intentionally short and may limit long-range debugging.
- Grafana Cloud plan limits, pricing, and recommended collector distribution may change before deployment.

## Alternatives considered

- **Grafana Alloy instead of the upstream collector:** Grafana recommends Alloy for production and it may simplify support, but the upstream collector is already pinned locally and keeps the initial pipeline vendor-neutral. Alloy remains a deployment-time option if its configuration preserves the same OTLP and privacy contract.
- **Honeycomb or Datadog:** strong managed observability, but introduce different pricing and vendor surfaces without a current requirement.
- **Self-host Grafana, Tempo, Loki, and Prometheus:** avoids SaaS data transfer but creates substantial availability, storage, upgrades, and backup work.
- **Direct exporter from every service:** rejected because it duplicates credentials and filtering logic and makes egress harder to control.
- **Application logs as deletion audit:** rejected because logs are sampled/retained for operations and cannot provide transactional proof.

## Specification alignment

This decision implements the OpenTelemetry design and privacy-safe correlation fields in [section 18](../spec.md#18-observability), plus the telemetry prohibitions in [section 10.3](../spec.md#103-trust-boundaries). It introduces no specification deviation.

## Revisit trigger

Revisit before WP-5.4 and WP-7.4 using current Grafana pricing, EU availability, and collector guidance; if telemetry volume exceeds budget; if the upstream collector lacks a required processor; or if privacy tests cannot guarantee the approved attribute surface.

## References

- [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/)
- [OpenTelemetry security guidance](https://opentelemetry.io/docs/security/)
- [Grafana Cloud OTLP ingestion](https://grafana.com/docs/grafana-cloud/send-data/otlp/)
- [Sending OpenTelemetry data to Grafana Cloud](https://grafana.com/docs/grafana-cloud/send-data/otlp/send-data-otlp/)
- [Grafana Cloud pricing](https://grafana.com/pricing/?tab=free)
