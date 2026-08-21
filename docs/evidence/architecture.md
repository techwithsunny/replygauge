# ResolveLab architecture and trust boundaries

This diagram describes the implemented product boundary. Dashed lines carry allowlisted telemetry;
solid lines carry typed application data. The public sample stops before private storage and the
external model provider: it uses bundled synthetic data and deterministic local evaluation.

```mermaid
flowchart LR
    subgraph Client["Browser boundary"]
      Visitor["Anonymous or authenticated user"]
    end

    subgraph App["Application boundary"]
      Web["Next.js web + self-hosted auth"]
      API["FastAPI workspace API"]
      Gateway["Provider-neutral model gateway"]
    end

    subgraph Private["Private data boundary"]
      Store["S3-compatible object storage"]
      DB[("PostgreSQL + pgvector")]
      Temporal["Temporal control plane"]
      Worker["Privacy + evaluation worker"]
    end

    subgraph External["External provider boundary"]
      Provider["Configured model provider"]
      OTel["OTLP backend"]
    end

    Visitor -->|"same-origin session"| Web
    Visitor -->|"short-lived signed CSV POST"| Store
    Web -->|"short-lived scoped token"| API
    API -->|"workspace predicates + forced RLS"| DB
    API -->|"bounded object read/delete"| Store
    API -->|"identifier-only workflow start"| Temporal
    Temporal -->|"identifier-only activity input"| Worker
    Worker -->|"redacted rows + aggregates"| DB
    Worker -->|"typed redacted operation"| Gateway
    Gateway -->|"privacy scan + budget reservation"| Provider
    Web -. "allowlisted spans" .-> OTel
    API -. "allowlisted spans" .-> OTel
    Worker -. "allowlisted spans" .-> OTel
```

## Evaluation sequence

```mermaid
flowchart TD
    Fixture["Versioned synthetic fixture"] --> Hash["Record dataset hash + split seed"]
    Hash --> Split["Stratified train / validation / test split"]
    Split --> Taxonomy["Build taxonomy from train only"]
    Taxonomy --> Candidate["Score bounded workflow candidate"]
    Candidate --> Evidence{"Allowed evidence present?"}
    Evidence -->|"No or risk override"| Review["Human review / abstain"]
    Evidence -->|"Yes"| Holdout["Evaluate on held-out tickets"]
    Holdout --> Metrics["Quality + projected deflection + review + cost + latency"]
    Metrics --> Report["Report + aggregate-only brief + disabled n8n template"]
```

## Boundary rules

| Boundary              | Enforced rule                                                                                                                                 | Evidence                                                                                                                                         |
| --------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| Raw → redacted        | Raw objects cannot reach analysis before redaction and explicit approval; raw deletion has a hard deadline                                    | [Privacy ADR](../adr/0012-presidio-redaction-boundary.md), [retention ADR](../adr/0014-retention-enforcement-and-deletion.md)                    |
| Workspace → workspace | API predicates and forced PostgreSQL row-level security make cross-workspace resources indistinguishable from missing resources               | [Authentication ADR](../adr/0010-auth-schema-and-workspace-enforcement.md), [security tests](../../services/api/tests/test_security_postgres.py) |
| Workflow → worker     | Temporal histories contain identifiers and versions, never ticket bodies or provider payloads                                                 | [Temporal ADR](../adr/0022-temporal-workflow-boundary.md), [workflow tests](../../services/worker/tests/test_temporal_workflow.py)               |
| Worker → provider     | The gateway requires typed operations, outbound privacy scan, schema validation, timeouts, fingerprints, and budget reservation               | [Gateway ADR](../adr/0018-governed-model-gateway.md), [gateway tests](../../services/api/tests/test_model_gateway.py)                            |
| Services → telemetry  | A closed application allowlist and collector deletion pass reject ticket text, prompts, filenames, raw workspace IDs, secrets, and raw errors | [Telemetry ADR](../adr/0025-application-telemetry-boundary.md), [telemetry tests](../../services/api/tests/test_telemetry_api.py)                |

Production topology, resource limits, and the explicit “not yet deployed” boundary are recorded in
[ADR-0032](../adr/0032-deployment-and-operations.md).
