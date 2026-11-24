# Lab 01 Subarchitecture — Platform Bring-Up and System Framing

## Status

- **Lab:** 01 — AI System Architecture and ML Lifecycle
- **State:** reference implementation exists in `lab-01/reference/watchtower/`
- **Depends on:** none

## Goal

Provide a reproducible local platform and system framing that every later WatchTower lab extends.

## Components

| Component | Implementation | Purpose |
|---|---|---|
| Emulator | Floci container on `:4566` | Local AWS-compatible control/data plane |
| IaC | `infra/bootstrap.sh`, `infra/teardown.sh` | Idempotent resource lifecycle |
| Config | `src/watchtower/config.py`, `.env` | Single endpoint/resource config source |
| Storage adapter | `src/watchtower/storage.py` | S3 bucket/object operations |
| Queue adapter | `src/watchtower/events.py` | SQS queue/DLQ/send/receive/delete |
| Catalog adapter | `src/watchtower/catalog.py` | DynamoDB cameras/events CRUD |
| Seed | `scripts/seed_cameras.py` | Deterministic 3 cameras, 5 clips |
| Verify | `scripts/verify.py` | Machine-checkable acceptance |

## Resource Contract

- Buckets: `wt-raw`, `wt-curated`, `wt-models`
- Tables: `wt-cameras` (PK `camera_id`), `wt-events` (PK `event_id`, GSI `camera_id-captured_at-index`)
- Queues: `wt-frame-jobs` with DLQ `wt-frame-dlq`, `maxReceiveCount=5`
- Logs: `/watchtower/lab1` (or `WT_SKIP_LOGS=1` documented)

## Interfaces for Next Labs

- **Lab 02** writes ingested clips/manifests to `wt-raw`/`wt-curated`, consumes `wt-frame-jobs`.
- **Lab 03** reads curated datasets, writes model artifacts to `wt-models`.
- **Lab 04** writes events to `wt-events`, reads camera config from `wt-cameras`.
- **Lab 05** runs `make lint && make test && make verify` in CI.
- **Lab 06** monitors DLQ depth, event rates, service health.

## Risks / Gaps

- No real IAM/KMS/multi-account controls (deferred).
- Emulator behavior may differ from AWS; record substitutions.
- Seed data is metadata-only until Lab 02.