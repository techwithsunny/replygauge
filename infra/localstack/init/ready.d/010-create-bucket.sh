#!/bin/sh
set -eu

awslocal s3api head-bucket --bucket resolvelab-local >/dev/null 2>&1 \
  || awslocal s3api create-bucket --bucket resolvelab-local >/dev/null
