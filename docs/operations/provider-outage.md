# Provider-outage runbook

| Boundary             | Safe behavior                                                         | Recovery proof                                                  |
| -------------------- | --------------------------------------------------------------------- | --------------------------------------------------------------- |
| Hostinger VPS        | Service is unavailable; do not redirect to the n8n host               | VPS status, container health, HTTPS synthetic smoke             |
| PostgreSQL           | Fail readiness and reject mutations                                   | Read/write health, checksums, deletion/cost gauges              |
| External S3          | Reject upload intent; keep deletion obligations durable               | Synthetic private stat/read/delete and zero overdue raw objects |
| Self-hosted Temporal | Stop new private evaluations; public deterministic sample may remain  | Namespace health and retry without duplicate usage              |
| Grafana Cloud        | Bounded exporter retry; use content-free container health temporarily | Export resumes and gap is recorded                              |
| DNS/TLS              | Do not bypass HTTPS or expose internal ports                          | Authoritative DNS and Caddy certificate recovery                |
| Email/model          | Reject gated operation or abstain; sample remains zero-model          | Approved provider status and synthetic adapter proof            |

Claude drafts have their own off switch. Set `RESOLVELAB_MODEL_PROVIDER=deterministic` and restart the
API. Every dataset then gets the built-in check, and consent already given stays recorded. A site that
reached its daily spending limit refuses new drafts until 00:00 UTC, and nothing needs restarting.

Check official status, record safe timestamps only, and avoid retries that duplicate cost. Do not switch
providers during an incident without prior data-term, region, deletion, budget, and adapter approval.
