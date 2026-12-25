#!/usr/bin/env sh
set -eu

repository_root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
scanner_image=$(sed -n '1p' "$repository_root/infra/security/trivy-image.txt")
cache_directory=${RESOLVELAB_TRIVY_CACHE_DIR:-"$repository_root/.local/trivy-cache"}
mode=${1:-all}

mkdir -p "$cache_directory"
docker image inspect "$scanner_image" >/dev/null 2>&1 || docker pull "$scanner_image"

scan_filesystem() {
  docker run --rm \
    --volume "$repository_root:/workspace:ro" \
    --volume "$cache_directory:/root/.cache/trivy" \
    "$scanner_image" fs \
    --ignorefile /workspace/.trivyignore.yaml \
    --exit-code 1 \
    --ignore-unfixed \
    --scanners vuln,secret,misconfig \
    --severity HIGH,CRITICAL \
    --skip-dirs /workspace/.git \
    --skip-dirs /workspace/.local \
    --skip-dirs /workspace/artifacts \
    --skip-dirs /workspace/node_modules \
    --skip-dirs /workspace/.venv \
    /workspace
}

scan_image() {
  docker run --rm \
    --volume /var/run/docker.sock:/var/run/docker.sock \
    --volume "$cache_directory:/root/.cache/trivy" \
    --volume "$repository_root/.trivyignore.yaml:/workspace/.trivyignore.yaml:ro" \
    "$scanner_image" image \
    --ignorefile /workspace/.trivyignore.yaml \
    --exit-code 1 \
    --ignore-unfixed \
    --scanners vuln,secret,misconfig \
    --severity HIGH,CRITICAL \
    "$1"
}

scan_containers() {
  docker build --file "$repository_root/apps/web/Dockerfile" \
    --tag resolvelab-web:security-scan "$repository_root"
  docker build --file "$repository_root/services/api/Dockerfile" \
    --tag resolvelab-api:security-scan "$repository_root"
  docker build --file "$repository_root/services/worker/Dockerfile" \
    --tag resolvelab-worker:security-scan "$repository_root"
  docker build --file "$repository_root/infra/otel-collector/Dockerfile" \
    --tag resolvelab-otel-collector:security-scan "$repository_root"

  scan_image resolvelab-web:security-scan
  scan_image resolvelab-api:security-scan
  scan_image resolvelab-worker:security-scan
  scan_image resolvelab-otel-collector:security-scan
}

case "$mode" in
  filesystem)
    scan_filesystem
    ;;
  images)
    scan_containers
    ;;
  all)
    scan_filesystem
    scan_containers
    ;;
  *)
    echo "Usage: $0 [filesystem|images|all]" >&2
    exit 2
    ;;
esac
