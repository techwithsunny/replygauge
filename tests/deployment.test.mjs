import assert from "node:assert/strict";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { spawnSync } from "node:child_process";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

const root = new URL("../", import.meta.url);
const read = (path) => readFile(new URL(path, root), "utf8");

test("production Compose is pinned, private, and resource-capped", async () => {
  const [local, production, smokeOverlay, caddy] = await Promise.all([
    read("compose.yaml"),
    read("compose.production.yaml"),
    read("compose.production-smoke.yaml"),
    read("infra/caddy/Caddyfile"),
  ]);

  for (const image of [
    "caddy:2.11.4-alpine",
    "pgvector/pgvector:0.8.5-pg17-bookworm",
    "temporalio/server:1.31.2",
    "temporalio/admin-tools:1.31.2",
    "otel/opentelemetry-collector-contrib:0.167.0",
  ]) {
    assert.match(production, new RegExp(image.replaceAll(".", "\\.")));
  }
  assert.equal((production.match(/^\s+ports:/gm) ?? []).length, 1);
  assert.match(production, /RESOLVELAB_AUTH_ISSUER: https:\/\/\$\{RESOLVELAB_DOMAIN:/);
  assert.match(production, /RESOLVELAB_AUTH_JWKS_URL: http:\/\/web:3000\/api\/auth\/jwks/);
  assert.doesNotMatch(production, /RESOLVELAB_AUTH_JWKS_URL: https:\/\//);
  assert.match(production, /RESOLVELAB_TEMPORAL_DEPLOYMENT: private_network/);
  assert.match(production, /RESOLVELAB_TEMPORAL_ADDRESS: temporal:7233/);
  assert.match(production, /RESOLVELAB_BACKUP_S3_SERVER_SIDE_ENCRYPTION: "true"/);
  assert.doesNotMatch(production, /auto-setup|render|neon|temporal cloud/i);
  assert.match(caddy, /reverse_proxy web:3000/);
  assert.match(caddy, /request_body/);

  assert.equal((local.match(/RESOLVELAB_S3_REGION: us-east-1/g) ?? []).length, 2);
  assert.match(
    local,
    /RESOLVELAB_SAMPLE_RATE_LIMIT_REQUESTS: \$\{RESOLVELAB_SAMPLE_RATE_LIMIT_REQUESTS:-10\}/,
  );

  assert.match(smokeOverlay, /synthetic-only/);
  assert.match(smokeOverlay, /object-store-smoke-data/);
  assert.match(smokeOverlay, /RESOLVELAB_BACKUP_S3_SECRET_KEY: resolvelab-smoke-only/);
  assert.doesNotMatch(smokeOverlay, /production\.env|CHANGE_ME/);
});

test("runtime budget guard accepts the declared KVM 2 allocation", () => {
  const services = {
    caddy: { cpus: 0.1, mem_limit: 64 * 1024 ** 2 },
    postgres: { cpus: 0.4, mem_limit: 1024 * 1024 ** 2 },
    temporal: { cpus: 0.35, mem_limit: 1024 * 1024 ** 2 },
    "otel-collector": { cpus: 0.1, mem_limit: 512 * 1024 ** 2 },
    api: { cpus: 0.25, mem_limit: 640 * 1024 ** 2 },
    worker: { cpus: 0.55, mem_limit: 1792 * 1024 ** 2 },
    web: { cpus: 0.2, mem_limit: 512 * 1024 ** 2 },
  };
  const result = spawnSync(
    "node",
    [fileURLToPath(new URL("infra/deployment/resource-budget.mjs", root))],
    {
      encoding: "utf8",
      input: JSON.stringify({ services }),
    },
  );
  assert.equal(result.status, 0, result.stderr);
  assert.match(result.stdout, /1\.95 vCPU, 5\.44 GiB/);
});

test("resource smoke needs no host Node.js runtime", async () => {
  const smoke = await read("infra/deployment/resource-smoke.sh");

  assert.match(smoke, /node:24\.24\.0-bookworm-slim node infra\/deployment\/resource-budget\.mjs/);
  assert.match(smoke, /--network none --read-only --security-opt no-new-privileges/);
  assert.doesNotMatch(smoke, /^node .*resource-budget\.mjs/m);
});

test("operational assets cover recovery, visibility, smoke, and response", async () => {
  const [alerts, dashboardText, smoke, collector, operationsIndex, backup, transfer] =
    await Promise.all([
      read("infra/observability/alert-rules.yaml"),
      read("infra/observability/grafana-dashboard.json"),
      read("infra/deployment/smoke.sh"),
      read("infra/otel-collector/config.production.yaml"),
      read("docs/operations/README.md"),
      read("infra/postgres/backup-production.sh"),
      read("infra/postgres/backup-transfer.py"),
    ]);

  for (const id of [
    "raw-deletion-overdue",
    "deletion-failure",
    "cost-accounting-mismatch",
    "dead-letter-growth",
    "active-run-backlog",
    "model-error-rate",
    "application-error-rate",
  ]) {
    assert.match(alerts, new RegExp(`id: ${id}`));
  }
  const alertConfiguration = alerts
    .split("\n")
    .filter((line) => !line.trimStart().startsWith("#"))
    .join("\n");
  assert.doesNotMatch(
    alertConfiguration,
    /ticket_text|filename|object_key|prompt|user_id|workspace_id/,
  );

  const dashboard = JSON.parse(dashboardText);
  assert.equal(dashboard.uid, "resolvelab-operations-v1");
  assert.ok(dashboard.panels.length >= 9);
  assert.match(dashboardText, /resolvelab_product_event_count_total/);
  assert.match(dashboardText, /Privacy-safe launch events/);
  assert.doesNotMatch(dashboardText, /filename|ticket_text|prompt|user_id|workspace_id/);
  assert.match(smoke, /\/api\/health\/live/);
  assert.match(smoke, /\/sample\?autostart=1/);
  assert.match(collector, /attributes\/privacy/);
  for (const database of ["resolvelab", "temporal", "temporal_visibility"]) {
    assert.match(backup, new RegExp(database));
  }
  assert.match(transfer, /SseS3/);
  assert.match(transfer, /timedelta\(days=7\)/);

  for (const runbook of [
    "deployment.md",
    "rollback.md",
    "backup-restore.md",
    "incident-response.md",
    "provider-outage.md",
  ]) {
    assert.match(operationsIndex, new RegExp(`\\(${runbook.replace(".", "\\.")}\\)`));
  }
});

test("remote smoke remains a protected manual operation", async () => {
  const workflow = await read(".github/workflows/deployment-smoke.yml");
  assert.match(workflow, /^\s+workflow_dispatch:$/m);
  assert.match(workflow, /environment: \$\{\{ inputs\.environment \}\}/);
  assert.doesNotMatch(workflow, /^\s+(push|pull_request):$/m);
  assert.match(workflow, /actions\/checkout@[0-9a-f]{40}/);
  assert.match(workflow, /RESOLVELAB_SMOKE_BASE_URL: \$\{\{ inputs\.base_url \}\}/);
});

test("shell operations scripts pass a syntax check", () => {
  for (const path of [
    "infra/deployment/assemble-production-env.sh",
    "infra/deployment/deploy-hostinger.sh",
    "infra/deployment/resource-smoke.sh",
    "infra/deployment/smoke.sh",
    "infra/postgres/backup-production.sh",
    "infra/postgres/migrate.sh",
    "infra/postgres/restore-drill.sh",
    "infra/postgres/restore-production-drill.sh",
    "infra/temporal/create-namespace.sh",
    "infra/temporal/prepare-databases.sh",
    "infra/temporal/setup-postgres.sh",
  ]) {
    const result = spawnSync("sh", ["-n", fileURLToPath(new URL(path, root))], {
      encoding: "utf8",
    });
    assert.equal(result.status, 0, `${path}: ${result.stderr}`);
  }
});

test("production environment assembly selects rotated credentials safely", async () => {
  const [assembly, deploy] = await Promise.all([
    read("infra/deployment/assemble-production-env.sh"),
    read("infra/deployment/deploy-hostinger.sh"),
  ]);

  assert.match(assembly, /\[ "\$\(id -u\)" -ne 0 \]/);
  assert.match(assembly, /!\/\^GRAFANA_CLOUD_API_KEY=/);
  assert.match(assembly, /!\/\^RESOLVELAB_VERIFICATION_EMAIL_/);
  assert.match(assembly, /grafana\.token/);
  assert.match(assembly, /\^glc_\[A-Za-z0-9\._-\]\+\=\{0,2\}\$/);
  assert.doesNotMatch(assembly, /\*\[!A-Za-z0-9\._-\]\*/);
  assert.match(assembly, /Duplicate production environment variables detected/);
  assert.match(assembly, /Missing non-empty production environment variable/);
  assert.match(assembly, /Browser upload origin must match the public S3 endpoint host/);
  assert.match(assembly, /chown root:root/);
  assert.match(assembly, /chmod 600/);
  assert.doesNotMatch(assembly, /set -x|echo \"\$grafana_token\"/);
  assert.match(deploy, /stat -c '%U'/);
  assert.match(deploy, /must be owned by root/);
  assert.match(deploy, /RESOLVELAB_EXPECTED_UPLOAD_ORIGIN/);
});

test("Claude stays off in production until the provider, key and daily limit are all set", async () => {
  const [compose, example, assembly] = await Promise.all([
    read("compose.production.yaml"),
    read("infra/deployment/hostinger.env.example"),
    read("infra/deployment/assemble-production-env.sh"),
  ]);
  assert.match(
    compose,
    /RESOLVELAB_MODEL_PROVIDER: \$\{RESOLVELAB_MODEL_PROVIDER:-deterministic\}/,
  );
  // One container gets the key, and an unset limit stays unset so the API can refuse to start.
  assert.equal(compose.match(/^ +RESOLVELAB_ANTHROPIC_API_KEY:/gm).length, 1);
  assert.match(compose, /\$\{RESOLVELAB_MODEL_SITE_DAILY_LIMIT_USD:-\}/);
  assert.match(example, /^RESOLVELAB_MODEL_PROVIDER=deterministic$/m);
  assert.match(example, /^RESOLVELAB_ANTHROPIC_API_KEY=$/m);

  const start = assembly.indexOf("environment_value() {");
  const check = assembly.slice(start, assembly.indexOf("s3_public_endpoint=", start));
  const directory = await mkdtemp(join(tmpdir(), "replygauge-model-env-"));
  try {
    const file = join(directory, "production.env");
    for (const [contents, status] of [
      ["", 0],
      ["RESOLVELAB_MODEL_PROVIDER=deterministic\n", 0],
      ["RESOLVELAB_MODEL_PROVIDER=openai\n", 2],
      ["RESOLVELAB_MODEL_PROVIDER=anthropic\n", 2],
      ["RESOLVELAB_MODEL_PROVIDER=anthropic\nRESOLVELAB_ANTHROPIC_API_KEY=synthetic\n", 2],
      [
        "RESOLVELAB_MODEL_PROVIDER=anthropic\nRESOLVELAB_ANTHROPIC_API_KEY=\nRESOLVELAB_MODEL_SITE_DAILY_LIMIT_USD=1\n",
        2,
      ],
      [
        "RESOLVELAB_MODEL_PROVIDER=anthropic\nRESOLVELAB_ANTHROPIC_API_KEY=synthetic\nRESOLVELAB_MODEL_SITE_DAILY_LIMIT_USD=1\n",
        0,
      ],
    ]) {
      await writeFile(file, contents);
      const result = spawnSync("sh", ["-euc", `temporary_file="$1"\n${check}`, "sh", file], {
        encoding: "utf8",
      });
      assert.equal(result.status, status, contents + result.stderr);
      assert.doesNotMatch(result.stderr + result.stdout, /synthetic/);
    }
  } finally {
    await rm(directory, { force: true, recursive: true });
  }
});

test("production environment example contains placeholders only", async () => {
  const example = await read("infra/deployment/hostinger.env.example");
  assert.match(example, /CHANGE_ME/);
  assert.match(example, /RESOLVELAB_BACKUP_S3_SECRET_KEY=CHANGE_ME/);
  assert.doesNotMatch(example, /AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9_]{20,}/);
});

test("every scan exception is registered, names exact files and has an expiry", async () => {
  const [exceptions, register] = await Promise.all([
    read(".trivyignore.yaml"),
    read("docs/security/vulnerability-exceptions.md"),
  ]);
  const activeRegister = register.split("## Closed exceptions")[0];
  for (const entry of exceptions.split(/^  - id: /m).slice(1)) {
    const id = entry.split("\n")[0];
    const expiry = entry.match(/^    expired_at: (\d{4}-\d{2}-\d{2})$/m);
    assert.ok(expiry, `${id} has no expiry`);
    assert.ok(activeRegister.includes(id), `${id} is not in the register`);
    assert.ok(activeRegister.includes(expiry[1]), `${id} has a different expiry in the register`);
    const paths = [...entry.matchAll(/^      - (.+)$/gm)].map((match) => match[1]);
    if (!id.startsWith("CVE-")) assert.ok(paths.length > 0, `${id} covers every file`);
    for (const path of paths)
      assert.match(path, /^[\w./-]+\.\w+$/, `${path} is not one exact file`);
  }
});
