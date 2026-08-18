#!/bin/sh
set -eu

psql --set=ON_ERROR_STOP=1 <<'SQL'
CREATE TABLE IF NOT EXISTS public.schema_migrations (
  version text PRIMARY KEY,
  applied_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
);
SQL

for migration in /migrations/*.sql; do
  version="$(basename "$migration")"
  applied="$(psql --tuples-only --no-align --set=ON_ERROR_STOP=1 --set=version="$version" <<'SQL'
SELECT EXISTS (SELECT 1 FROM public.schema_migrations WHERE version = :'version');
SQL
)"

  if [ "$applied" = "t" ]; then
    continue
  fi

  psql --set=ON_ERROR_STOP=1 --set=migration="$migration" --set=version="$version" <<'SQL'
BEGIN;
\i :migration
INSERT INTO public.schema_migrations (version) VALUES (:'version');
COMMIT;
SQL
done
