#!/bin/sh
set -eu

source_database="${RESOLVELAB_RESTORE_SOURCE_DATABASE:-resolvelab}"
target_database="${RESOLVELAB_RESTORE_TARGET_DATABASE:-resolvelab_restore_drill}"

if [ "$source_database" = "$target_database" ]; then
  echo "Restore drill source and target must differ" >&2
  exit 2
fi

case "$target_database" in
  *_restore_drill) ;;
  *)
    echo "Restore drill target must end with _restore_drill" >&2
    exit 2
    ;;
esac

archive_path="$(mktemp /tmp/resolvelab-restore-drill.XXXXXX.dump)"
cleanup() {
  rm -f "$archive_path"
  dropdb --if-exists --force "$target_database" >/dev/null
}
trap cleanup EXIT INT TERM

dropdb --if-exists --force "$target_database" >/dev/null
createdb "$target_database"

pg_dump --format=custom --no-owner --no-acl --dbname="$source_database" --file="$archive_path"
pg_restore --exit-on-error --no-owner --no-acl --dbname="$target_database" "$archive_path"

source_count="$(psql --dbname="$source_database" --tuples-only --no-align --command='SELECT COUNT(*) FROM public.schema_migrations')"
target_count="$(psql --dbname="$target_database" --tuples-only --no-align --command='SELECT COUNT(*) FROM public.schema_migrations')"
target_vector="$(psql --dbname="$target_database" --tuples-only --no-align --command="SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')")"
missing_checksums="$(psql --dbname="$target_database" --tuples-only --no-align --command='SELECT COUNT(*) FROM public.schema_migrations WHERE checksum_sha256 IS NULL')"

if [ "$source_count" -lt 1 ] || [ "$source_count" != "$target_count" ]; then
  echo "Restore drill migration count mismatch" >&2
  exit 1
fi
if [ "$target_vector" != "t" ]; then
  echo "Restore drill is missing pgvector" >&2
  exit 1
fi
if [ "$missing_checksums" != "0" ]; then
  echo "Restore drill found migrations without checksums" >&2
  exit 1
fi

echo "Restore drill passed: schema and migration checksums verified"
