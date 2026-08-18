# ADR-0007: Pinned n8n export/import contract

- Status: Accepted
- Date: 2026-08-17
- Scope: WP-0.2; generator and CI import test begin in WP-6.2

## Context

The public-beta n8n artifact is a disabled implementation template, not deployed automation. Workflow JSON is an application-level interchange format whose node versions and import behavior change across n8n releases. Generating against `latest` or a moving `stable` tag would make an old ResolveLab report impossible to reproduce.

## Decision

1. ResolveLab's first supported export target is **n8n 2.33.1**.
2. Repository fixtures and generated metadata identify the contract as `n8n@2.33.1` plus a ResolveLab template-schema version. The workflow's node `typeVersion` values are pinned explicitly.
3. WP-6.2 will run import and validation against the exact `n8nio/n8n:2.33.1` container. The platform-specific image digest is captured in infrastructure lock metadata at implementation time; CI never uses `latest` or `stable`.
4. Generated workflows are inactive, contain only a Manual Trigger and example synthetic ticket, contain no credential IDs or live endpoints, and expose all required secret values as documented environment-variable placeholders.
5. The import test starts a clean temporary n8n instance with network-dependent nodes disabled, imports the artifact, exports it again, and asserts the required nodes, branches, inactivity, node versions, absence of credentials, and absence of schedules/webhooks.
6. An export remains downloadable even when the user's installed n8n is newer, but ResolveLab claims compatibility only with 2.33.1 until an additional version passes the same test matrix.
7. n8n is not added to the WP-0.2 Compose stack or as an application dependency. The pin records a future compatibility target only.

WP-6.2 resolved the official multi-platform `n8nio/n8n:2.33.1` manifest to
`sha256:5dcddc592d31f3a2b5e778097c161fe7d7e323dbd852a4b64a9be5931fd20fc0` on
2026-08-18 and records the implemented safety boundary in [ADR-0028](0028-disabled-n8n-template-boundary.md).

## Consequences

### Positive

- Export behavior and portfolio evidence are reproducible.
- A clean-container import test detects schema and node-version drift before release.
- The template cannot accidentally begin processing live tickets after import.
- Supporting another n8n version becomes an explicit, testable change.

### Costs and risks

- Users on older or much newer releases may see import migrations or warnings.
- Security fixes may require advancing the pin and regenerating golden exports.
- A container import test will add CI time and maintenance in WP-6.2.
- A tag alone is not immutable, so implementation must lock the resolved platform digest as specified.

## Alternatives considered

- **Resolve the newest stable release during every build:** rejected because outputs and CI behavior would change without a repository diff.
- **Delay choosing a version until WP-6.2:** rejected because specification section 24 requires the supported contract during milestone 0.
- **Target the older 1.x format:** rejected because a new public product should validate against a current 2.x contract rather than begin on a legacy major.
- **Use n8n Cloud as the compatibility test:** rejected because it requires an external account and cannot guarantee a clean, pinned instance.
- **Deploy directly to a user's n8n:** rejected; export is intentionally a reviewable, disabled file.

## Specification alignment

This decision makes [section 16](../spec.md#16-n8n-export-contract) reproducible and preserves the required inactive, manual-trigger, credential-free boundary. It introduces no specification deviation.

## Revisit trigger

Revisit immediately for a security advisory affecting 2.33.1 or its bundled nodes, before WP-6.2 implementation, when the import/export round trip fails, or when user evidence justifies another supported release. Upgrade one pinned version at a time with fixture and CI evidence.

## References

- [n8n releases](https://github.com/n8n-io/n8n/releases)
- [n8n Docker image tags](https://hub.docker.com/r/n8nio/n8n/tags)
- [n8n workflow export and import](https://docs.n8n.io/workflows/export-import/)
- [n8n workflow object](https://docs.n8n.io/api/api-reference/#tag/Workflow)
