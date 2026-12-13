#!/usr/bin/env bash
# Remove every WatchTower Lab 01 resource. Safe when nothing exists.
# Best effort: a failure on one resource does not stop the rest.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

_SAVED_AWS_ENDPOINT_URL="${AWS_ENDPOINT_URL:-}"
_SAVED_DVC_ENDPOINT_URL="${DVC_ENDPOINT_URL:-}"
if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  . ./.env
  set +a
fi
# Preserve container-provided endpoints (docker compose sets these).
if [[ -n "${_SAVED_AWS_ENDPOINT_URL}" ]]; then export AWS_ENDPOINT_URL="${_SAVED_AWS_ENDPOINT_URL}"; fi
if [[ -n "${_SAVED_DVC_ENDPOINT_URL}" ]]; then export DVC_ENDPOINT_URL="${_SAVED_DVC_ENDPOINT_URL}"; fi

ENDPOINT="${AWS_ENDPOINT_URL:-http://localhost:4566}"
export AWS_DEFAULT_REGION="${AWS_DEFAULT_REGION:-us-east-1}"
export AWS_ACCESS_KEY_ID="${AWS_ACCESS_KEY_ID:-test}"
export AWS_SECRET_ACCESS_KEY="${AWS_SECRET_ACCESS_KEY:-test}"

RAW_BUCKET="${WT_RAW_BUCKET:-wt-raw}"
CURATED_BUCKET="${WT_CURATED_BUCKET:-wt-curated}"
MODELS_BUCKET="${WT_MODELS_BUCKET:-wt-models}"
CAMERAS_TABLE="${WT_CAMERAS_TABLE:-wt-cameras}"
EVENTS_TABLE="${WT_EVENTS_TABLE:-wt-events}"
FRAME_QUEUE="${WT_FRAME_QUEUE:-wt-frame-jobs}"
FRAME_DLQ="${WT_FRAME_DLQ:-wt-frame-dlq}"
LOG_GROUP="${WT_LOG_GROUP:-/watchtower/lab1}"

AWS=(aws --endpoint-url "$ENDPOINT")

if ! "${AWS[@]}" s3 ls >/dev/null 2>&1; then
  echo "teardown: $ENDPOINT not reachable, nothing to do"
  exit 0
fi

echo "teardown: $ENDPOINT"

delete_queue() {
  local name="$1" url
  url="$("${AWS[@]}" sqs get-queue-url --queue-name "$name" --output text --query QueueUrl 2>/dev/null)"
  [[ -z "$url" ]] && return 0
  "${AWS[@]}" sqs purge-queue --queue-url "$url" >/dev/null 2>&1
  "${AWS[@]}" sqs delete-queue --queue-url "$url" >/dev/null 2>&1
  echo "  - queue $name"
}

delete_table() {
  local name="$1"
  "${AWS[@]}" dynamodb describe-table --table-name "$name" >/dev/null 2>&1 || return 0
  "${AWS[@]}" dynamodb delete-table --table-name "$name" >/dev/null 2>&1
  echo "  - table $name"
}

delete_bucket() {
  local name="$1"
  "${AWS[@]}" s3api head-bucket --bucket "$name" >/dev/null 2>&1 || return 0
  "${AWS[@]}" s3 rm "s3://$name" --recursive >/dev/null 2>&1
  "${AWS[@]}" s3api delete-bucket --bucket "$name" >/dev/null 2>&1
  echo "  - bucket $name"
}

delete_log_group() {
  local name="$1"
  "${AWS[@]}" logs delete-log-group --log-group-name "$name" >/dev/null 2>&1 || return 0
  echo "  - log group $name"
}

delete_queue "$FRAME_QUEUE"
delete_queue "$FRAME_DLQ"
delete_table "$EVENTS_TABLE"
delete_table "$CAMERAS_TABLE"
delete_bucket "$RAW_BUCKET"
delete_bucket "$CURATED_BUCKET"
delete_bucket "$MODELS_BUCKET"
delete_log_group "$LOG_GROUP"

echo "teardown: complete"
