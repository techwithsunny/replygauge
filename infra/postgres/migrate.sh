#!/bin/sh
set -eu

if [ -n "${RESOLVELAB_DATABASE_URL:-}" ]; then
  PGDATABASE="$RESOLVELAB_DATABASE_URL"
  export PGDATABASE
fi

psql --set=ON_ERROR_STOP=1 <<'SQL'
CREATE TABLE IF NOT EXISTS public.schema_migrations (
  version text PRIMARY KEY,
  checksum_sha256 text,
  applied_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
);
ALTER TABLE public.schema_migrations
  ADD COLUMN IF NOT EXISTS checksum_sha256 text;
SQL

for migration in /migrations/*.sql; do
  version="$(basename "$migration")"
  checksum_sha256="$(sha256sum "$migration" | cut -d ' ' -f 1)"
  psql \
    --set=ON_ERROR_STOP=1 \
    --set=migration="$migration" \
    --set=version="$version" \
    --set=checksum_sha256="$checksum_sha256" <<'SQL'
BEGIN;
SELECT pg_advisory_xact_lock(712047404);
SELECT
  EXISTS (
    SELECT 1 FROM public.schema_migrations WHERE version = :'version'
  ) AS migration_applied,
  EXISTS (
    SELECT 1
    FROM public.schema_migrations
    WHERE version = :'version'
      AND checksum_sha256 IS NOT NULL
      AND checksum_sha256 <> :'checksum_sha256'
  ) AS checksum_mismatch
\gset
\if :checksum_mismatch
  \echo 'Refusing changed migration:' :version
  \quit 3
\endif
\if :migration_applied
  UPDATE public.schema_migrations
  SET checksum_sha256 = COALESCE(checksum_sha256, :'checksum_sha256')
  WHERE version = :'version';
\else
  \i :migration
  INSERT INTO public.schema_migrations (version, checksum_sha256)
  VALUES (:'version', :'checksum_sha256');
\endif
COMMIT;
SQL
done
