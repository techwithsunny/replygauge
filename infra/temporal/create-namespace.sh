#!/bin/sh
set -eu

: "${TEMPORAL_ADDRESS:?TEMPORAL_ADDRESS is required}"
: "${RESOLVELAB_TEMPORAL_NAMESPACE:?RESOLVELAB_TEMPORAL_NAMESPACE is required}"

if temporal operator namespace describe \
  --address "$TEMPORAL_ADDRESS" \
  --namespace "$RESOLVELAB_TEMPORAL_NAMESPACE" >/dev/null 2>&1; then
  echo "Temporal namespace already exists"
else
  temporal operator namespace create \
    --address "$TEMPORAL_ADDRESS" \
    --namespace "$RESOLVELAB_TEMPORAL_NAMESPACE" \
    --retention 7d
fi

temporal operator namespace describe \
  --address "$TEMPORAL_ADDRESS" \
  --namespace "$RESOLVELAB_TEMPORAL_NAMESPACE" >/dev/null

echo "Temporal namespace preparation passed"
