#!/bin/sh
set -eu

source_dir="${RESOLVELAB_PRODUCTION_SOURCE_DIR:-/home/replygauge/.config/resolvelab}"
output_file="${RESOLVELAB_PRODUCTION_ENV_FILE:-/etc/resolvelab/production.env}"
expected_owner="${RESOLVELAB_PRODUCTION_SOURCE_OWNER:-replygauge}"

if [ "$(id -u)" -ne 0 ]; then
  echo "Production environment assembly must run as root" >&2
  exit 2
fi

case "$output_file" in
  /*/production.env) ;;
  *) echo "Production environment output must be an absolute production.env path" >&2; exit 2 ;;
esac

required_files="
production-static.env
generated-secrets.env
application.env
backup.env
email.env
grafana.token
"

# Optional. It turns Claude drafts on; without it they stay off.
model_file=""
if [ -e "$source_dir/model.env" ] || [ -L "$source_dir/model.env" ]; then
  model_file="model.env"
fi

for name in $required_files $model_file; do
  path="$source_dir/$name"
  if [ ! -f "$path" ] || [ -L "$path" ]; then
    echo "Missing or unsafe protected production input: $name" >&2
    exit 2
  fi
  if [ "$(stat -c '%a' "$path")" != "600" ] || \
    [ "$(stat -c '%U' "$path")" != "$expected_owner" ]; then
    echo "Protected production input must be mode 0600 and owned by $expected_owner: $name" >&2
    exit 2
  fi
done

grafana_token="$(sed -n '1p' "$source_dir/grafana.token")"
if [ "$(awk 'END { print NR }' "$source_dir/grafana.token")" -ne 1 ]; then
  echo "Rotated Grafana token must contain exactly one line" >&2
  exit 2
fi
if ! printf '%s\n' "$grafana_token" | grep -Eq '^glc_[A-Za-z0-9._-]+={0,2}$'; then
  echo "Rotated Grafana token has an invalid format" >&2
  exit 2
fi

output_dir="${output_file%/*}"
umask 077
mkdir -p "$output_dir"
chmod 700 "$output_dir"
temporary_file="$(mktemp "$output_dir/.production.env.XXXXXX")"
cleanup() {
  rm -f "$temporary_file"
}
trap cleanup EXIT INT TERM

# Static launch settings are authoritative except for delivery credentials,
# which come from the separately rotated email file.
awk '!/^RESOLVELAB_VERIFICATION_EMAIL_/' \
  "$source_dir/production-static.env" >"$temporary_file"

# The raw rotated token is authoritative. Never copy a previous Grafana key
# that may remain in the generated-secret bundle after rotation.
awk '!/^GRAFANA_CLOUD_API_KEY=/' \
  "$source_dir/generated-secrets.env" >>"$temporary_file"

for name in application.env backup.env email.env $model_file; do
  printf '\n' >>"$temporary_file"
  awk 'NF > 0' "$source_dir/$name" >>"$temporary_file"
done
printf '\nGRAFANA_CLOUD_API_KEY=%s\n' "$grafana_token" >>"$temporary_file"

duplicates="$(sed -n 's/^\([A-Z0-9_]*\)=.*/\1/p' "$temporary_file" | sort | uniq -d)"
if [ -n "$duplicates" ]; then
  echo "Duplicate production environment variables detected" >&2
  exit 2
fi

required_variables="
RESOLVELAB_DOMAIN
RESOLVELAB_TLS_CONTACT_EMAIL
RESOLVELAB_POSTGRES_PASSWORD
RESOLVELAB_DATABASE_URL
RESOLVELAB_AUTH_DATABASE_URL
BETTER_AUTH_SECRET
RESOLVELAB_RATE_LIMIT_HASH_SALT
RESOLVELAB_TELEMETRY_HASH_SALT
RESOLVELAB_BROWSER_UPLOAD_ORIGIN
RESOLVELAB_S3_HOST
RESOLVELAB_S3_PUBLIC_ENDPOINT
RESOLVELAB_S3_REGION
RESOLVELAB_S3_BUCKET
RESOLVELAB_S3_ACCESS_KEY
RESOLVELAB_S3_SECRET_KEY
RESOLVELAB_BACKUP_S3_HOST
RESOLVELAB_BACKUP_S3_REGION
RESOLVELAB_BACKUP_S3_BUCKET
RESOLVELAB_BACKUP_S3_ACCESS_KEY
RESOLVELAB_BACKUP_S3_SECRET_KEY
GRAFANA_CLOUD_OTLP_ENDPOINT
GRAFANA_CLOUD_INSTANCE_ID
GRAFANA_CLOUD_API_KEY
RESOLVELAB_VERIFICATION_EMAIL_ENDPOINT
RESOLVELAB_VERIFICATION_EMAIL_BEARER_TOKEN
RESOLVELAB_VERIFICATION_EMAIL_FROM
"
for name in $required_variables; do
  if ! grep -Eq "^${name}=.+" "$temporary_file"; then
    echo "Missing non-empty production environment variable: $name" >&2
    exit 2
  fi
done
if grep -Eq '=CHANGE_ME([[:space:]]|$)' "$temporary_file"; then
  echo "Production environment still contains a placeholder" >&2
  exit 2
fi

environment_value() {
  sed -n "s/^$1=//p" "$temporary_file"
}

case "$(environment_value RESOLVELAB_MODEL_PROVIDER)" in
  ""|deterministic) ;;
  anthropic)
    for name in RESOLVELAB_ANTHROPIC_API_KEY RESOLVELAB_MODEL_SITE_DAILY_LIMIT_USD; do
      if ! grep -Eq "^${name}=[^[:space:]]+$" "$temporary_file"; then
        echo "RESOLVELAB_MODEL_PROVIDER=anthropic also needs $name" >&2
        exit 2
      fi
    done
    ;;
  *)
    echo "RESOLVELAB_MODEL_PROVIDER must be deterministic or anthropic" >&2
    exit 2
    ;;
esac

s3_public_endpoint="$(environment_value RESOLVELAB_S3_PUBLIC_ENDPOINT)"
browser_upload_origin="$(environment_value RESOLVELAB_BROWSER_UPLOAD_ORIGIN)"
case "$s3_public_endpoint" in
  *://*|*/*|*:*|*[!A-Za-z0-9.-]*)
    echo "RESOLVELAB_S3_PUBLIC_ENDPOINT must be an exact HTTPS host without a scheme, path, or port" >&2
    exit 2
    ;;
esac
case "$browser_upload_origin" in
  https://*) ;;
  *)
    echo "RESOLVELAB_BROWSER_UPLOAD_ORIGIN must be an exact HTTPS origin" >&2
    exit 2
    ;;
esac
upload_host="${browser_upload_origin#https://}"
case "$upload_host" in
  */*|*:*|*[!A-Za-z0-9.-]*)
    echo "RESOLVELAB_BROWSER_UPLOAD_ORIGIN must not contain a path, query, fragment, or port" >&2
    exit 2
    ;;
esac
if [ "$upload_host" != "$s3_public_endpoint" ]; then
  echo "Browser upload origin must match the public S3 endpoint host" >&2
  exit 2
fi

chown root:root "$temporary_file"
chmod 600 "$temporary_file"
mv -f "$temporary_file" "$output_file"
trap - EXIT INT TERM

echo "Root-owned ReplyGauge production environment assembled without exposing values"
