#!/usr/bin/env bash
set -euo pipefail

repository_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
test_directory="$(mktemp -d "${TMPDIR:-/tmp}/resolvelab-n8n.XXXXXX")"
trap 'rm -rf -- "$test_directory"' EXIT

mkdir -p "$test_directory/user"
chmod 0777 "$test_directory" "$test_directory/user"

cd "$repository_root"
uv run --locked python infra/n8n/contract_test.py generate "$test_directory/workflow.json"

image_reference="$(uv run --locked python -c 'import json; print(json.load(open("infra/n8n/image.lock.json"))["reference"])')"
docker run --rm \
  --network none \
  --user "$(id -u):$(id -g)" \
  --env N8N_BLOCK_ENV_ACCESS_IN_NODE=true \
  --env N8N_COMMUNITY_PACKAGES_ENABLED=false \
  --env N8N_DIAGNOSTICS_ENABLED=false \
  --env N8N_PERSONALIZATION_ENABLED=false \
  --env N8N_TEMPLATES_ENABLED=false \
  --env N8N_USER_FOLDER=/files/user \
  --env N8N_VERSION_NOTIFICATIONS_ENABLED=false \
  --volume "$test_directory:/files" \
  --entrypoint sh \
  "$image_reference" \
  -c 'n8n import:workflow --input=/files/workflow.json && n8n export:workflow --all --output=/files/roundtrip.json'

uv run --locked python infra/n8n/contract_test.py validate-round-trip \
  "$test_directory/roundtrip.json"
