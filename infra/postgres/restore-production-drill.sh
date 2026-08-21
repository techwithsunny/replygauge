#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
  echo "usage: restore-production-drill.sh database/<timestamp>.tar.gz" >&2
  exit 2
fi

object_key="$1"
root_dir="$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)"
env_file="${RESOLVELAB_PRODUCTION_ENV_FILE:-/etc/resolvelab/production.env}"
backup_root="${RESOLVELAB_BACKUP_WORK_DIR:-/var/backups/resolvelab}"

case "$object_key" in
  database/*.tar.gz) ;;
  *) echo "Backup key must match database/<opaque timestamp>.tar.gz" >&2; exit 2 ;;
esac
if [ ! -f "$env_file" ] || [ ! -d "$backup_root" ]; then
  echo "Production environment file or root-only backup work directory is missing" >&2
  exit 2
fi

umask 077
work_dir="$(mktemp -d "$backup_root/restore.XXXXXX")"
cleanup() {
  for database in resolvelab_restore_drill temporal_restore_drill temporal_visibility_restore_drill; do
    compose exec -T postgres dropdb --username=resolvelab --if-exists --force "$database" >/dev/null 2>&1 || true
  done
  rm -f "$work_dir/archive.tar.gz" "$work_dir"/*.dump
  rmdir "$work_dir" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

compose() {
  docker compose --project-name resolvelab-production --env-file "$env_file" \
    -f "$root_dir/compose.production.yaml" "$@"
}

compose run --rm -T backup-transfer download "$object_key" >"$work_dir/archive.tar.gz"
tar -C "$work_dir" -xzf "$work_dir/archive.tar.gz"
for database in resolvelab temporal temporal_visibility; do
  test -s "$work_dir/$database.dump"
  target="${database}_restore_drill"
  compose exec -T postgres createdb --username=resolvelab "$target"
  compose exec -T postgres pg_restore --username=resolvelab --exit-on-error \
    --no-owner --no-acl --dbname="$target" <"$work_dir/$database.dump"
done

migrations="$(compose exec -T postgres psql --username=resolvelab --dbname=resolvelab_restore_drill \
  --tuples-only --no-align --command='SELECT COUNT(*) FROM public.schema_migrations')"
temporal_tables="$(compose exec -T postgres psql --username=resolvelab --dbname=temporal_restore_drill \
  --tuples-only --no-align --command="SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public'")"
visibility_tables="$(compose exec -T postgres psql --username=resolvelab --dbname=temporal_visibility_restore_drill \
  --tuples-only --no-align --command="SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public'")"

if [ "$migrations" -lt 1 ] || [ "$temporal_tables" -lt 1 ] || [ "$visibility_tables" -lt 1 ]; then
  echo "Restore drill verification failed" >&2
  exit 1
fi

echo "Production backup restore drill passed in disposable databases"
