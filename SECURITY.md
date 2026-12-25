# Security policy

## Report a vulnerability

Please don't open a public issue. Open the repository's **Security** tab, choose
**Report a vulnerability**, and include the steps to reproduce it, the impact, and the commit you
tested. If GitHub doesn't show that option, contact the owner through their GitHub profile.

Never include credentials, real ticket text, or other people's data in a report.

## Supported version

ReplyGauge is pre-release software. Only the latest commit on `main` gets security fixes.

## Scope

Useful reports include cross-workspace access, sign-in or permission bypass, ticket text or secrets in
logs or telemetry, unsafe file handling, and ways around the usage limits. Please test against a local
copy, not <https://replygauge.app>.

There is no guaranteed response time. The
[threat model](docs/security/threat-model.md) lists the current controls and known risks.
