#!/bin/sh
set -eu

: "${POSTGRES_SEEDS:?POSTGRES_SEEDS is required}"
: "${POSTGRES_USER:?POSTGRES_USER is required}"
: "${POSTGRES_PWD:?POSTGRES_PWD is required}"

setup_database() {
  database=$1
  schema_directory=$2
  state_file="/state/$database"

  if [ ! -f "$state_file" ]; then
    echo "Missing prepared schema state for $database" >&2
    exit 1
  fi

  if [ "$(cat "$state_file")" = "bootstrap" ]; then
    temporal-sql-tool \
      --plugin postgres12 \
      --ep "$POSTGRES_SEEDS" \
      -u "$POSTGRES_USER" \
      --pw "$POSTGRES_PWD" \
      -p "${DB_PORT:-5432}" \
      --db "$database" \
      setup-schema -v 0.0
  fi

  temporal-sql-tool \
    --plugin postgres12 \
    --ep "$POSTGRES_SEEDS" \
    -u "$POSTGRES_USER" \
    --pw "$POSTGRES_PWD" \
    -p "${DB_PORT:-5432}" \
    --db "$database" \
    update-schema -d "$schema_directory"
}

setup_database temporal /etc/temporal/schema/postgresql/v12/temporal/versioned
setup_database temporal_visibility /etc/temporal/schema/postgresql/v12/visibility/versioned

echo "Temporal schema setup passed"
