# ReplyGauge repository rules

These instructions apply to every contributor and coding agent working in this repository.

## Required context

- Read `docs/spec.md` and `docs/roadmap.md` completely before feature work.
- Implement one roadmap work packet at a time and do not expand its scope silently.
- Record architecture changes and deliberate specification deviations in `docs/adr/`.

## Data safety and privacy

- Use synthetic ticket data only.
- Never put real customer data in tests, fixtures, screenshots, logs, traces, analytics, examples, or commits.
- Never commit `.env` files, credentials, secrets, uploaded files, raw ticket text, or private provider responses.
- Never expose secrets, raw uploaded text, prompts containing ticket text, or PII in telemetry.
- Treat all uploads as sensitive even when a user says they are anonymised.

## Engineering workflow

- Preserve unrelated changes and do not overwrite another contributor's work.
- Ask before adding a production dependency.
- Add or update tests in the same pull request as an implementation.
- Run formatting, linting, type-checking, and relevant tests before declaring work complete.
- Keep `main` runnable and use small feature branches and pull requests for roadmap packets.
- Pin runtime, application, and infrastructure dependencies; commit their lockfiles.
- Keep provider-specific SDK types behind internal interfaces.
- Do not claim that tests, deployments, GitHub pushes, or external resources succeeded without direct evidence.

## Scope and release controls

- Do not add model calls, uploads, authentication, or private-data processing before their roadmap packets.
- Do not create cloud resources, enable paid plans, purchase domains, or add billable APIs without explicit owner approval and a cost explanation.
- The repository is public under the MIT licence. Do not change the licence or commit anything that cannot be public.
- Do not use ChatGPT Sites, `.openai/hosting.json`, or ChatGPT-managed hosting for this product.
