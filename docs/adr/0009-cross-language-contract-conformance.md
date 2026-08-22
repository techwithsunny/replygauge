# ADR-0009: Cross-language contract conformance

- Status: Accepted
- Date: 2026-08-17
- Scope: WP-0.3 and subsequent wire-contract changes

## Context

ReplyGauge has a TypeScript web application and Python API/worker. Both runtimes must reject malformed data at their boundaries without exposing database models, provider SDK types, or orchestration SDK types as public contracts. An automatic code-generation toolchain would add production or build dependencies before the contract surface is stable, while handwritten interfaces without shared tests could silently drift.

## Decision

1. Public and cross-process JSON uses explicit `snake_case` wire fields and a required semantic `contract_version`. Version `1.0.0` is the only accepted product-contract version in WP-0.3.
2. Python contracts live in the `resolvelab-contracts` workspace package as frozen Pydantic models with unknown fields forbidden. TypeScript contracts live in `@resolvelab/contracts` as readonly interfaces plus exact-key runtime validators.
3. Neither runtime's database entities, provider SDK types, Temporal types, nor UI view models are wire contracts. Adapters map those types at the boundary.
4. `fixtures/contracts/v1/manifest.json` is the shared conformance corpus. Python and TypeScript test every listed valid and invalid payload. The run-state graph is also exercised from one shared transition fixture.
5. Negative model-output fixtures permanently cover missing citations, an unknown decision, and confidence components outside `[0, 1]`. New validation rules require a negative fixture in both runtimes.
6. The validators are strict rather than forward-compatible: adding, removing, or renaming a field requires a reviewed versioning decision and a compatibility plan. Optional concepts are represented by required nullable fields where a normalized wire shape benefits from determinism.
7. No TypeScript runtime validation dependency is added during WP-0.3. The existing pinned Pydantic dependency is reused by the shared Python contract package.

## Consequences

### Positive

- Each runtime validates at trust boundaries and catches unexpected fields.
- One synthetic corpus proves that both implementations agree on the cases that matter to the roadmap.
- Wire shapes remain independent of storage and external providers.
- The packet adds no new third-party production dependency.

### Costs and risks

- Two validator implementations must be updated together.
- Example-based conformance cannot prove equivalence for every possible JSON value.
- Strict exact-key validation makes shape changes intentionally explicit and potentially breaking.
- The TypeScript validators contain repetitive code until the contract set is large enough to justify code generation.

## Alternatives considered

- **Generate TypeScript from Pydantic/OpenAPI immediately:** reduces duplicate type declarations but adds generation tooling and can blur internal API models with durable domain contracts before routes exist.
- **Make JSON Schema the only source and validate it at runtime:** portable, but would require adding and pinning runtime validators or maintaining another validation layer.
- **Add Zod and derive TypeScript types:** excellent TypeScript ergonomics, but it is a new production dependency and still does not generate the Python behavior automatically.
- **Use TypeScript definitions only:** cannot enforce Python input validation and would make the service boundary dependent on frontend tooling.
- **Rely only on golden examples without strict validators:** rejected because extra fields and invalid cross-field combinations could enter the domain.

## Specification alignment

This decision implements the typed boundary in [section 10.1](../spec.md#101-technology-choices), the API and model-gateway contract requirements in [sections 13–14](../spec.md#13-api-outline), and the cross-runtime contract tests in [section 20](../spec.md#20-testing-strategy). It introduces no specification deviation.

## Revisit trigger

Revisit when a second contract version must be supported concurrently, the duplicated validators produce repeated drift, more than one external client consumes the API, or a pinned code generator can remove duplication without exporting internal framework types.

## References

- [Pydantic models](https://docs.pydantic.dev/latest/concepts/models/)
- [Pydantic strict mode](https://docs.pydantic.dev/latest/concepts/strict_mode/)
- [TypeScript narrowing with type predicates](https://www.typescriptlang.org/docs/handbook/2/narrowing.html#using-type-predicates)
- [JSON Schema overview](https://json-schema.org/overview/what-is-jsonschema)
