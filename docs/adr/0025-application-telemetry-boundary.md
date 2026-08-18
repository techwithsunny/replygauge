# ADR-0025: Privacy-safe application telemetry boundary

- Status: Accepted
- Date: 2026-08-18
- Scope: WP-5.4

## Context

ADR-0006 selected OpenTelemetry and an OTLP Collector but deliberately deferred application
instrumentation. ResolveLab now needs correlated operational evidence across HTTP requests, model
calls, durable activities, database budget reservations, and private object-storage operations. The
observability path must be useful without becoming a second store for uploaded content or secrets.

## Decision

1. The API and worker use OpenTelemetry Python 1.44.0; the Next.js server uses the OpenTelemetry API
   1.9.1 and Node SDK/exporter 0.221.0. All versions and transitive dependencies are locked.
2. Each process owns and shuts down its SDK providers. An absent endpoint creates an in-process,
   no-export SDK so tests and account-free execution do not attempt network access.
3. Instrumentation is manual at the trust boundaries: server HTTP, model gateway, database budget
   reservation, object-store adapter, and Temporal activity. Temporal workflow code remains free of
   SDK calls so replay stays deterministic.
4. Application instrumentation accepts only a closed attribute allowlist. String values must match a
   bounded identifier/route grammar. Raw paths, query strings, headers, filenames, object keys,
   prompts, ticket text, model output, and exception messages cannot be passed to the facade.
5. Workspace correlation is the first 96 bits of SHA-256 over an environment-specific secret salt and
   opaque workspace identifier. The raw identifier and salt are never emitted. Production and staging
   refuse startup without the salt.
6. Errors record only the exception class and error status. They do not use automatic exception
   recording, stack capture, or exception messages.
7. Metrics are aggregate counters and duration histograms keyed only by safe route templates,
   operation names, configuration IDs, activity names, and result classes.
8. The Collector is the only egress point and deletes common credential, cookie, URL, connection
   string, and exception fields before local debug export. Application allowlist tests remain the
   primary privacy control; the processor is defense in depth.
9. Browser code does not contain exporter credentials or export directly. Current web instrumentation
   is server-only through Next.js instrumentation and application-controlled OTLP configuration. The
   exporter drops spans not created by ResolveLab's named instrumentation scope, preventing framework
   spans with an uncontrolled attribute surface from leaving the process.

## Consequences

Operational traces can correlate a run across service boundaries and aggregate reliability, latency,
usage, and cost without ticket content. Manual instrumentation is less comprehensive than broad
auto-instrumentation, but its field surface is reviewable and testable. Adding a new telemetry field
requires a deliberate code and privacy-test change.

## Alternatives considered

- Automatic HTTP/database instrumentation was deferred because default semantic attributes can add
  URLs, statements, headers, or exception details outside the product allowlist.
- Logging raw exceptions and filtering only in the Collector was rejected because sensitive content
  would already have crossed the application boundary.
- Direct browser-to-Grafana export was rejected because it exposes credentials and bypasses the
  application/Collector boundary.
- Vendor SDKs were rejected to preserve the OTLP boundary selected in ADR-0006.

## Specification alignment

This implements specification sections 18 and 10.3 and WP-5.4 without changing the selected
production backend or creating an external telemetry account.

## Revisit trigger

Revisit before production deployment, before any new telemetry attribute, or if automatic
instrumentation can be proven to preserve the same strict attribute and exception contract.

## References

- [ADR-0006](0006-telemetry-backend.md)
- [OpenTelemetry Python](https://opentelemetry.io/docs/languages/python/)
- [OpenTelemetry JavaScript](https://opentelemetry.io/docs/languages/js/)
