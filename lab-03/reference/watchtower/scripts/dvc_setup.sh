#!/usr/bin/env bash
set -euo pipefail

# Idempotent DVC setup for local S3-compatible remote (Floci by default, MinIO optional).
# Run inside the docker container.

REMOTE_NAME="${DVC_REMOTE_NAME:-storage}"
BUCKET="${WT_DVC_BUCKET:-wt-dvc}"
ENDPOINT="${DVC_ENDPOINT_URL:-http://floci:4566}"
ACCESS_KEY="${DVC_ACCESS_KEY_ID:-${AWS_ACCESS_KEY_ID:-test}}"
SECRET_KEY="${DVC_SECRET_ACCESS_KEY:-${AWS_SECRET_ACCESS_KEY:-test}}"
REGION="${AWS_DEFAULT_REGION:-us-east-1}"

# Ensure the DVC bucket exists on the S3-compatible endpoint.
python - <<PY
import boto3, os
from botocore.config import Config
s3 = boto3.client(
    "s3",
    endpoint_url="${ENDPOINT}",
    region_name="${REGION}",
    aws_access_key_id="${ACCESS_KEY}",
    aws_secret_access_key="${SECRET_KEY}",
    config=Config(s3={"addressing_style": "path"}),
)
name = "${BUCKET}"
existing = {b["Name"] for b in s3.list_buckets().get("Buckets", [])}
if name not in existing:
    s3.create_bucket(Bucket=name)
    print("created bucket", name)
else:
    print("bucket exists", name)
PY

if [ ! -d .dvc ]; then
  dvc init --no-scm -f
  echo "dvc initialized"
else
  echo "dvc already initialized"
fi

if dvc remote list | awk '{print $1}' | grep -qx "$REMOTE_NAME"; then
  dvc remote modify "$REMOTE_NAME" url "s3://$BUCKET/watchtower"
else
  dvc remote add -d "$REMOTE_NAME" "s3://$BUCKET/watchtower"
fi

dvc remote modify "$REMOTE_NAME" endpointurl "$ENDPOINT"
dvc remote modify "$REMOTE_NAME" use_ssl false
dvc remote modify "$REMOTE_NAME" access_key_id "$ACCESS_KEY"
dvc remote modify "$REMOTE_NAME" secret_access_key "$SECRET_KEY"

dvc config core.analytics false >/dev/null 2>&1 || true
dvc config core.autostage false >/dev/null 2>&1 || true

echo "dvc remote configured: $REMOTE_NAME -> s3://$BUCKET/watchtower ($ENDPOINT)"
