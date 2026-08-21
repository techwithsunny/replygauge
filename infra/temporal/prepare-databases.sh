#!/bin/sh
set -eu

: "${PGHOST:?PGHOST is required}"
: "${PGUSER:?PGUSER is required}"
: "${PGPASSWORD:?PGPASSWORD is required}"

state_directory=/state
mkdir -p "$state_directory"

for database in temporal temporal_visibility; do
  exists="$(
    psql --dbname=postgres --tuples-only --no-align \
      --command="SELECT EXISTS (SELECT 1 FROM pg_database WHERE datname = '$database')"
  )"
  if [ "$exists" != "t" ]; then
    psql --dbname=postgres --set=ON_ERROR_STOP=1 --set=database="$database" <<'SQL'
SELECT format('CREATE DATABASE %I', :'database')
\gexec
SQL
  fi

  schema_exists="$(
    psql --dbname="$database" --tuples-only --no-align \
      --command="SELECT to_regclass('public.schema_version') IS NOT NULL"
  )"
  if [ "$schema_exists" = "t" ]; then
    printf '%s\n' update >"$state_directory/$database"
  else
    printf '%s\n' bootstrap >"$state_directory/$database"
  fi
done

echo "Temporal database preparation passed"
