#!/bin/sh
set -eu

project_name="resolvelab-resource-smoke"
root_dir="$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)"
env_file="$(mktemp /tmp/resolvelab-resource-smoke.XXXXXX)"
transfer_body="$(mktemp /tmp/resolvelab-backup-transfer.XXXXXX)"

cleanup() {
  docker compose --project-name "$project_name" --env-file "$env_file" \
    -f "$root_dir/compose.production.yaml" -f "$root_dir/compose.production-smoke.yaml" \
    --profile operations down --volumes --remove-orphans >/dev/null 2>&1 || true
  rm -f "$env_file" "$transfer_body"
}
trap cleanup EXIT INT TERM

cat >"$env_file" <<'EOF'
RESOLVELAB_DOMAIN=localhost
RESOLVELAB_TLS_CONTACT_EMAIL=smoke@example.invalid
RESOLVELAB_HTTP_PORT=18080
RESOLVELAB_HTTPS_PORT=18443
RESOLVELAB_POSTGRES_PASSWORD=resolvelab-smoke-only
RESOLVELAB_DATABASE_URL=postgresql://resolvelab:resolvelab-smoke-only@postgres:5432/resolvelab
RESOLVELAB_AUTH_DATABASE_URL=postgresql://resolvelab:resolvelab-smoke-only@postgres:5432/resolvelab
BETTER_AUTH_SECRET=resolvelab-smoke-only-secret-that-is-long-enough-for-validation
RESOLVELAB_RATE_LIMIT_HASH_SALT=resolvelab-smoke-rate-limit
RESOLVELAB_TELEMETRY_HASH_SALT=resolvelab-smoke-telemetry
RESOLVELAB_S3_HOST=object-store
RESOLVELAB_S3_PUBLIC_ENDPOINT=localhost:19000
RESOLVELAB_BROWSER_UPLOAD_ORIGIN=http://localhost:19000
RESOLVELAB_S3_REGION=us-east-1
RESOLVELAB_S3_BUCKET=resolvelab-smoke
RESOLVELAB_S3_ACCESS_KEY=resolvelab-smoke
RESOLVELAB_S3_SECRET_KEY=resolvelab-smoke-only
RESOLVELAB_BACKUP_S3_HOST=object-store:9000
RESOLVELAB_BACKUP_S3_REGION=us-east-1
RESOLVELAB_BACKUP_S3_BUCKET=resolvelab-smoke
RESOLVELAB_BACKUP_S3_ACCESS_KEY=resolvelab-smoke
RESOLVELAB_BACKUP_S3_SECRET_KEY=resolvelab-smoke-only
GRAFANA_CLOUD_OTLP_ENDPOINT=http://127.0.0.1:4318
GRAFANA_CLOUD_INSTANCE_ID=smoke
GRAFANA_CLOUD_API_KEY=smoke
RESOLVELAB_PUBLIC_SAMPLE_ENABLED=true
EOF

compose() {
  docker compose --project-name "$project_name" --env-file "$env_file" \
    -f "$root_dir/compose.production.yaml" -f "$root_dir/compose.production-smoke.yaml" "$@"
}

compose config --format json | docker run --rm --interactive \
  --network none --read-only --security-opt no-new-privileges \
  --cpus 0.10 --memory 128m --pids-limit 64 \
  --volume "$root_dir:/workspace:ro" --workdir /workspace \
  node:24.18.1-bookworm-slim node infra/deployment/resource-budget.mjs
compose up -d postgres object-store
compose run --rm temporal-database-init
compose run --rm temporal-schema
compose up -d temporal
compose run --rm temporal-namespace
compose run --rm postgres-migrate
compose up -d --build --wait
compose --profile operations build backup-transfer
RESOLVELAB_SMOKE_ALLOW_HTTP=true "$root_dir/infra/deployment/smoke.sh" http://localhost:18080
printf '%s' 'synthetic-backup-transfer-probe' | \
  compose run --rm -T backup-transfer upload database/synthetic-smoke.tar.gz
compose run --rm -T backup-transfer download database/synthetic-smoke.tar.gz >"$transfer_body"
if [ "$(cat "$transfer_body")" != "synthetic-backup-transfer-probe" ]; then
  echo "Private backup transfer round trip failed" >&2
  exit 1
fi
compose run --rm temporal-database-init
compose run --rm temporal-schema
compose run --rm temporal-namespace
compose ps

echo "Synthetic production-topology smoke and idempotent restart preparation passed"
