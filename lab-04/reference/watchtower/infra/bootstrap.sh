#!/usr/bin/env bash
# Create every WatchTower Lab 01 resource, if and only if it is missing.
# Safe to run repeatedly: existing resources print "=", new ones print "+".
set -euo pipefail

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
SKIP_LOGS="${WT_SKIP_LOGS:-0}"

AWS=(aws --endpoint-url "$ENDPOINT")

EVENTS_GSI_JSON='[{"IndexName":"camera_id-captured_at-index","KeySchema":[{"AttributeName":"camera_id","KeyType":"HASH"},{"AttributeName":"captured_at","KeyType":"RANGE"}],"Projection":{"ProjectionType":"ALL"}}]'

if ! command -v aws >/dev/null 2>&1; then
  echo "error: aws CLI not found. Install AWS CLI v2 and re-run." >&2
  exit 1
fi

if ! "${AWS[@]}" s3 ls >/dev/null 2>&1; then
  echo "error: cannot reach $ENDPOINT" >&2
  echo "       start the emulator with 'make up' and check AWS_ENDPOINT_URL in .env" >&2
  exit 1
fi

echo "bootstrap: $ENDPOINT"

ensure_bucket() {
  local name="$1"
  if "${AWS[@]}" s3api head-bucket --bucket "$name" >/dev/null 2>&1; then
    echo "  = bucket $name"
  else
    "${AWS[@]}" s3api create-bucket --bucket "$name" >/dev/null
    echo "  + bucket $name"
  fi
}

ensure_table() {
  local name="$1"
  shift
  if "${AWS[@]}" dynamodb describe-table --table-name "$name" >/dev/null 2>&1; then
    echo "  = table $name"
    return 0
  fi
  "${AWS[@]}" dynamodb create-table --table-name "$name" "$@" >/dev/null
  "${AWS[@]}" dynamodb wait table-exists --table-name "$name"
  echo "  + table $name"
}

ensure_queue() {
  local name="$1"
  local attributes="${2:-}"
  if "${AWS[@]}" sqs get-queue-url --queue-name "$name" >/dev/null 2>&1; then
    echo "  = queue $name"
  elif [[ -n "$attributes" ]]; then
    "${AWS[@]}" sqs create-queue --queue-name "$name" --attributes "$attributes" >/dev/null
    echo "  + queue $name"
  else
    "${AWS[@]}" sqs create-queue --queue-name "$name" >/dev/null
    echo "  + queue $name"
  fi
}

queue_url() {
  "${AWS[@]}" sqs get-queue-url --queue-name "$1" --output text --query QueueUrl
}

ensure_log_group() {
  local name="$1"
  if "${AWS[@]}" logs describe-log-groups --log-group-name-prefix "$name" \
      --query "logGroups[?logGroupName=='$name'].logGroupName" --output text 2>/dev/null \
      | grep -qx "$name"; then
    echo "  = log group $name"
    return 0
  fi
  if ! "${AWS[@]}" logs create-log-group --log-group-name "$name" >/dev/null 2>&1; then
    if [[ "$SKIP_LOGS" == "1" ]]; then
      echo "  ! log group $name skipped (WT_SKIP_LOGS=1)"
      return 0
    fi
    echo "  x cannot create log group $name" >&2
    echo "    if this emulator build lacks CloudWatch Logs, set WT_SKIP_LOGS=1 in .env" >&2
    return 1
  fi
  "${AWS[@]}" logs put-retention-policy \
    --log-group-name "$name" --retention-in-days 7 >/dev/null 2>&1 || true
  echo "  + log group $name"
}

ensure_bucket "$RAW_BUCKET"
ensure_bucket "$CURATED_BUCKET"
ensure_bucket "$MODELS_BUCKET"

ensure_table "$CAMERAS_TABLE" \
  --attribute-definitions AttributeName=camera_id,AttributeType=S \
  --key-schema AttributeName=camera_id,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST

ensure_table "$EVENTS_TABLE" \
  --attribute-definitions \
      AttributeName=event_id,AttributeType=S \
      AttributeName=camera_id,AttributeType=S \
      AttributeName=captured_at,AttributeType=S \
  --key-schema AttributeName=event_id,KeyType=HASH \
  --global-secondary-indexes "$EVENTS_GSI_JSON" \
  --billing-mode PAY_PER_REQUEST

ensure_queue "$FRAME_DLQ"
DLQ_ARN="$("${AWS[@]}" sqs get-queue-attributes \
  --queue-url "$(queue_url "$FRAME_DLQ")" \
  --attribute-names QueueArn \
  --output text --query 'Attributes.QueueArn')"

# JSON is passed as a document (leading "{") so the CLI does not split it as
# a shorthand map at the commas inside RedrivePolicy.
QUEUE_ATTRIBUTES='{"RedrivePolicy":"{\"deadLetterTargetArn\":\"'"$DLQ_ARN"'\",\"maxReceiveCount\":\"5\"}"}'

ensure_queue "$FRAME_QUEUE" "$QUEUE_ATTRIBUTES"
# Converge a queue that existed without (or with a stale) redrive policy.
"${AWS[@]}" sqs set-queue-attributes \
  --queue-url "$(queue_url "$FRAME_QUEUE")" \
  --attributes "$QUEUE_ATTRIBUTES" >/dev/null

if [[ "$SKIP_LOGS" == "1" ]]; then
  echo "  ! log group $LOG_GROUP skipped (WT_SKIP_LOGS=1)"
else
  ensure_log_group "$LOG_GROUP"
fi

echo "bootstrap: complete"
