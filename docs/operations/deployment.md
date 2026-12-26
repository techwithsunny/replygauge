# Deployment runbook

## Before any purchase

1. Run `./infra/deployment/resource-smoke.sh` on a 2 vCPU/8 GiB test machine. It starts the complete
   production topology with synthetic fixtures and disposable volumes, validates the 1.95 vCPU/5.44
   GiB runtime contract, and runs the public sample smoke.
2. Reject KVM 2 if services fail, swap continuously, CPU remains above 70%, memory remains above 75%,
   or the sample becomes unreliable. Do not reuse or test on the active n8n VPS.
3. Present the actual separate-VPS, domain, and S3 prices. Purchase only with fresh owner approval and
   a total at or below the agreed USD 20–22 monthly budget.

## One-time production preparation

1. Install supported Docker Engine, Compose v2, Git, `curl`, and `tar` on a fresh Ubuntu VPS. Create a
   non-root operator with SSH-key access; disable password/root SSH, enable automatic security updates,
   and allow inbound 22 from the operator IP plus public 80/443 only.
2. Clone the GitHub repository into `/opt/resolvelab`. Keep deployment manual; do not put a
   GitHub credential in a container. Select an owner-approved EU Hostinger location.
3. Store each provider credential in its dedicated operator-owned mode-`0600` source file. Run
   `sudo ./infra/deployment/assemble-production-env.sh` to select the authoritative rotated Grafana
   token and email credential, reject missing/duplicate/placeholder values, and atomically create the
   root-owned mode-`0600` `/etc/resolvelab/production.env` without printing values. Use
   `infra/deployment/hostinger.env.example` as the variable contract.
4. Create `/var/backups/resolvelab` root-owned mode `0700`. Configure a private external EU-region
   primary bucket and a separate EU-region backup bucket with server-side encryption and seven-day
   lifecycle. On the application bucket only, configure browser CORS for the exact production origin,
   `PUT`, and `Content-Type`; never use a wildcard origin or enable browser CORS on the backup bucket.
5. Point the approved domain to the new VPS only. Do not modify the n8n hostname or DNS records.
6. Import the checked-in dashboard and alert rules into Grafana Cloud's free tier.

The access-token issuer remains the public HTTPS origin. FastAPI retrieves the public signing keys
from `http://web:3000/api/auth/jwks` over the private Docker network so authentication does not depend
on a proxy round trip through Cloudflare. Never expose an internal service port to make JWKS retrieval
work.

## Release sequence

1. Use an exact commit on `main` whose CI/security checks and disposable staging smoke passed. Record
   SHA, operator, time, restore-drill result, and kill-switch state—never secrets or private content.
2. On the VPS, fetch and check out that exact SHA, then run:

   ```bash
   sudo RESOLVELAB_PRODUCTION_ENV_FILE=/etc/resolvelab/production.env \
     ./infra/deployment/deploy-hostinger.sh <full-approved-sha>
   ```

3. Confirm HTTPS, web/API/worker readiness, synthetic report, current telemetry, zero critical alerts,
   and a completed backup. Keep public sample disabled until this observation passes.
4. Enable the public sample with a deliberate environment change and repeat the deployment smoke.
   Private uploads remain disabled until email/provider/privacy release gates and the actual R2
   presign → browser PUT → stored-metadata → mismatch-deletion smoke pass.

## Turn on Claude drafts

Claude is off unless you do this. [ADR-0040](../adr/0040-consent-before-claude.md) has the rules.

1. In the Anthropic console, create a key used only by this site and set a monthly spending limit on it.
2. On the VPS, create `model.env` next to the other source files, owned by the operator with mode `0600`,
   before you put anything in it. Add three lines yourself: `RESOLVELAB_MODEL_PROVIDER=anthropic`,
   `RESOLVELAB_ANTHROPIC_API_KEY`, and `RESOLVELAB_MODEL_SITE_DAILY_LIMIT_USD` (start with `1`).
3. Run `assemble-production-env.sh` and deploy again. The script and the API both refuse a missing key or
   limit.
4. With a synthetic dataset, check that a draft before the tick shows configuration
   `deterministic-fake-v1`, tick the box, and check that the next one names Claude. That second draft is a
   paid call.

To turn it off, delete `model.env`, assemble, and deploy again.

## Stop conditions

Stop or roll back for migration checksum drift, failed restore evidence, swap pressure, PII/secret in
telemetry, overdue deletion, cost mismatch, growing dead letters, model calls in the zero-model sample,
cross-workspace access, or smoke failure.
