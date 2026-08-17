# ResolveLab contracts

This package owns versioned JSON boundaries shared by the TypeScript web application and Python services.

## Layout

- `src/`: readonly TypeScript types, strict runtime validators, and the run-state graph;
- `python/`: the `resolvelab-contracts` Pydantic workspace package;
- `../../fixtures/contracts/v1/`: the shared valid/invalid conformance corpus.

Wire fields use `snake_case`, require `contract_version`, and reject unknown properties. Database rows, provider objects, telemetry payloads, and view models must be mapped explicitly rather than treated as wire contracts.

Run the TypeScript and Python conformance suites through the root `pnpm run test` command. See [ADR-0009](../../docs/adr/0009-cross-language-contract-conformance.md) for versioning and ownership rules.
