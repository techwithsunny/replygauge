#!/bin/sh
set -eu

base_url="${1:-${RESOLVELAB_SMOKE_BASE_URL:-}}"
if [ -z "$base_url" ]; then
  echo "Provide the deployed base URL as an argument or RESOLVELAB_SMOKE_BASE_URL" >&2
  exit 2
fi

case "$base_url" in
  https://*) ;;
  http://*)
    if [ "${RESOLVELAB_SMOKE_ALLOW_HTTP:-false}" != "true" ]; then
      echo "HTTP smoke targets are allowed only for explicit local tests" >&2
      exit 2
    fi
    ;;
  *)
    echo "Smoke target must be an HTTP(S) origin" >&2
    exit 2
    ;;
esac

base_url="${base_url%/}"
health_body="$(mktemp /tmp/resolvelab-health.XXXXXX)"
sample_body="$(mktemp /tmp/resolvelab-sample.XXXXXX)"
response_headers="$(mktemp /tmp/resolvelab-headers.XXXXXX)"
cleanup() {
  rm -f "$health_body" "$sample_body" "$response_headers"
}
trap cleanup EXIT INT TERM

curl --fail --silent --show-error --location --max-time 30 \
  "$base_url/api/health/live" --output "$health_body"
if ! grep -Eq '"service"[[:space:]]*:[[:space:]]*"web"' "$health_body"; then
  echo "Web liveness response did not match the ReplyGauge contract" >&2
  exit 1
fi

curl --fail --silent --show-error --location --max-time 60 \
  "$base_url/sample?autostart=1" --dump-header "$response_headers" --output "$sample_body"
if ! grep -Fq "Projected deflection" "$sample_body"; then
  echo "Synthetic sample smoke did not render the evaluation report" >&2
  exit 1
fi
if ! grep -Fq "Synthetic" "$sample_body"; then
  echo "Synthetic sample smoke did not retain its data label" >&2
  exit 1
fi
expected_upload_origin="${RESOLVELAB_EXPECTED_UPLOAD_ORIGIN:-}"
if [ -n "$expected_upload_origin" ] && \
  ! grep -Fi "content-security-policy:" "$response_headers" | grep -Fq "$expected_upload_origin"; then
  echo "Content Security Policy does not allow the configured private upload origin" >&2
  exit 1
fi

echo "ReplyGauge deployment smoke passed: liveness, synthetic evaluation, and upload policy"
