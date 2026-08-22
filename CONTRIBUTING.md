# Contributing to ReplyGauge

ReplyGauge is built as a public engineering product, but no open-source licence has been selected yet.
Until the owner makes that decision, contributions are accepted only through the repository's normal
review workflow and all rights remain reserved.

## Before you start

Read [`docs/spec.md`](docs/spec.md), [`docs/roadmap.md`](docs/roadmap.md), and [`AGENTS.md`](AGENTS.md)
completely. Work on one roadmap packet at a time, preserve unrelated changes, and record material
architecture decisions in [`docs/adr/`](docs/adr/).

Only synthetic data belongs in this repository. Never add real ticket text, uploaded files, customer
names, credentials, provider responses, or screenshots containing private content—even in an ignored
test artifact. Treat every upload path as hostile and sensitive.

## Local setup

Follow the [root setup guide](README.md#start-locally) for the complete Compose environment. The public
sample requires no account, upload, paid model, or cloud resource.

For host-native checks, install the pinned runtimes and locked dependencies:

```bash
pnpm install --frozen-lockfile
uv sync --frozen --all-packages
```

## Branch and pull-request workflow

1. Start from current `main` and create a focused feature branch.
2. Implement one work packet without silently expanding its scope.
3. Add or update tests in the same change.
4. Run formatting, linting, type-checking, and the relevant unit, integration, browser, evaluation,
   security, or import checks.
5. Keep commits reviewable and use a draft pull request until the packet is complete.
6. Describe verification with direct evidence. Do not claim a test, push, deployment, or external
   resource succeeded unless it was observed.

The standard local quality commands are:

```bash
pnpm run format:check
pnpm run lint
pnpm run typecheck
pnpm run test
pnpm run test:integration
```

Run the narrower commands documented in the root README when a change touches recovery, security,
accessibility, performance, browser journeys, or n8n export compatibility.

## Engineering boundaries

- Keep provider-specific SDK types behind internal gateway interfaces.
- Keep model requests typed, versioned, privacy-scanned, budgeted, and schema-validated.
- Never emit ticket text, filenames, prompts, PII, secrets, or raw errors to logs or telemetry.
- Preserve workspace predicates, row-level security, idempotency, cancellation, retry, and cleanup
  behavior when changing private flows.
- Do not add a production dependency without owner approval.
- Do not create cloud resources, enable paid plans, purchase a domain, select a licence, or make the
  repository public without explicit owner approval.
- Keep `main` runnable.

## Tests and fixtures

Synthetic fixtures are generated from fixed seeds and verified byte for byte. When a contract or
evaluation intentionally changes, update its fixture, executable assertions, public status label,
and reproducibility identifiers together. A better-looking number without a documented evidence
change is a regression, not an improvement.

Portfolio captures use only the anonymous sample. Follow the
[evidence regeneration guide](docs/evidence/README.md) and open every generated image or video before
committing it.

## Pull-request checklist

- [ ] Scope matches one roadmap work packet.
- [ ] No real or private data is present.
- [ ] No secret, `.env` file, upload, provider payload, or credential is tracked.
- [ ] Tests cover the implementation and failure boundary.
- [ ] Formatting, linting, type-checking, and relevant tests pass.
- [ ] Documentation and ADRs reflect any changed behavior or architecture.
- [ ] Metrics distinguish measured, estimated, heuristic, and unavailable values.
- [ ] Screenshots and telemetry contain synthetic, aggregate, or allowlisted data only.
