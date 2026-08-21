#!/bin/sh
set -eu

root_dir="$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)"
env_file="${RESOLVELAB_PRODUCTION_ENV_FILE:-/etc/resolvelab/production.env}"
backup_root="${RESOLVELAB_BACKUP_WORK_DIR:-/var/backups/resolvelab}"
timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
object_key="database/${timestamp}.tar.gz"

if [ ! -f "$env_file" ]; then
  echo "Production environment file is missing" >&2
  exit 2
fi
if [ ! -d "$backup_root" ]; then
  echo "Create the root-only backup work directory before running this command" >&2
  exit 2
fi

umask 077
work_dir="$(mktemp -d "$backup_root/backup.XXXXXX")"
cleanup() {
  rm -f "$work_dir/resolvelab.dump" "$work_dir/temporal.dump" \
    "$work_dir/temporal_visibility.dump" "$work_dir/archive.tar.gz"
  rmdir "$work_dir" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

compose() {
  docker compose --project-name resolvelab-production --env-file "$env_file" \
    -f "$root_dir/compose.production.yaml" "$@"
}

for database in resolvelab temporal temporal_visibility; do
  compose exec -T postgres pg_dump --username=resolvelab --format=custom \
    --no-owner --no-acl --dbname="$database" >"$work_dir/$database.dump"
  test -s "$work_dir/$database.dump"
done

tar -C "$work_dir" -czf "$work_dir/archive.tar.gz" \
  resolvelab.dump temporal.dump temporal_visibility.dump
compose run --rm -T backup-transfer upload "$object_key" <"$work_dir/archive.tar.gz"

echo "Encrypted private database backup completed at $timestamp UTC; seven-day retention enforced"
