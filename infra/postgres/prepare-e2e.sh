#!/bin/sh
set -eu

psql --dbname=postgres --set=ON_ERROR_STOP=1 <<'SQL'
SELECT 'CREATE DATABASE resolvelab_e2e'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'resolvelab_e2e')\gexec
SQL

export PGDATABASE=resolvelab_e2e
exec /migrate.sh
