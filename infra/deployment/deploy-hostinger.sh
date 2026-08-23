#!/bin/sh
set -eu

root_dir="$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)"
env_file="${RESOLVELAB_PRODUCTION_ENV_FILE:-/etc/resolvelab/production.env}"
expected_revision="${1:-}"

if [ "$(uname -s)" != "Linux" ]; then
  echo "Hostinger deployment is supported only on the dedicated Linux VPS" >&2
  exit 2
fi
if [ ! -f "$env_file" ]; then
  echo "Missing root-owned environment file: $env_file" >&2
  exit 2
fi
if [ "$(stat -c '%a' "$env_file")" != "600" ]; then
  echo "Production environment file must have mode 0600" >&2
  exit 2
fi
if [ "$(stat -c '%U' "$env_file")" != "root" ]; then
  echo "Production environment file must be owned by root" >&2
  exit 2
fi
if [ -n "$(git -C "$root_dir" status --porcelain)" ]; then
  echo "Refusing deployment from a dirty working tree" >&2
  exit 2
fi
revision="$(git -C "$root_dir" rev-parse HEAD)"
if [ -n "$expected_revision" ] && [ "$revision" != "$expected_revision" ]; then
  echo "Checked-out revision does not match the approved release" >&2
  exit 2
fi
if [ "$(getconf _NPROCESSORS_ONLN)" -lt 2 ]; then
  echo "ReplyGauge requires at least 2 vCPU" >&2
  exit 2
fi
memory_kib="$(awk '/MemTotal/ {print $2}' /proc/meminfo)"
if [ "$memory_kib" -lt 7600000 ]; then
  echo "ReplyGauge requires an 8 GiB VPS class; host memory is below the safety floor" >&2
  exit 2
fi
free_kib="$(df -Pk "$root_dir" | awk 'NR == 2 {print $4}')"
if [ "$free_kib" -lt 20000000 ]; then
  echo "ReplyGauge requires at least 20 GB free before deployment" >&2
  exit 2
fi

compose() {
  docker compose --project-name resolvelab-production --env-file "$env_file" \
    -f "$root_dir/compose.production.yaml" "$@"
}

compose config --quiet
compose --profile operations build --pull
compose up -d postgres
compose run --rm temporal-database-init
compose run --rm temporal-schema
compose up -d temporal
compose run --rm temporal-namespace
compose run --rm postgres-migrate
compose up -d --wait

domain="$(sed -n 's/^RESOLVELAB_DOMAIN=//p' "$env_file")"
if [ -z "$domain" ]; then
  echo "RESOLVELAB_DOMAIN is missing" >&2
  exit 2
fi
upload_origin="$(sed -n 's/^RESOLVELAB_BROWSER_UPLOAD_ORIGIN=//p' "$env_file")"
if [ -z "$upload_origin" ]; then
  echo "RESOLVELAB_BROWSER_UPLOAD_ORIGIN is missing" >&2
  exit 2
fi
RESOLVELAB_EXPECTED_UPLOAD_ORIGIN="$upload_origin" \
  "$root_dir/infra/deployment/smoke.sh" "https://$domain"

echo "ReplyGauge deployed from approved revision $revision"
