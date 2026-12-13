# WatchTower Overall Architecture

This document defines the **end-state architecture** for the WatchTower course project. Each lab extends this system; later lab docs describe subarchitectures that plug into the same interfaces.

## System Goal

Build a CCTV surveillance platform for 40 cameras across 3 sites that:

- detects person/vehicle events,
- delivers operator alerts within a 60-second p95 budget,
- preserves privacy and auditability,
- remains reproducible from a clean clone.

## End-State Architecture

```text
                           ┌─────────────────────────────────────────────────────────────┐
                           │                       CONTROL PLANE                         │
                           │ CI/CD/CT | Observability | Audit | Privacy | Cost | Runbooks│
                           │        Lab 05      Lab 06     L07/08    L08      L06        │
                           └─────────────────────────────────────────────────────────────┘

ONLINE PATH
Cameras/RTSP -> Ingest & Sampling -> S3 Raw (wt-raw) -> Detector/Inference -> SQS Events/Jobs -> Alerting & Ops UI
   L01               L02                  L01                L03/L04               L01                 L06/L07

OFFLINE PATH
Labeled Frames -> Dataset Versions -> Training/Eval -> Model Registry/Store -> Promotion/Deploy -> Monitor/Retrain
     L02              L02                 L03            MLflow + wt-models        L05               L06

DATA/CATALOG
DynamoDB wt-cameras: camera metadata, site, status, policy
DynamoDB wt-events:  event records, camera/time GSI, audit fields
S3 wt-curated:       sampled frames, labels, manifests, eval slices
DuckDB warehouse:    analytical projection of curated labels (rebuildable)
CloudWatch/logs:     service/pipeline logs, audit signals
```

## Core Components

| Component | Tech | Owner lab | Contract |
|---|---|---|---|
| Local cloud/emulator | Docker Compose + Floci (`:4566`) | Lab 01 | `make up/down` |
| IaC/bootstrap | Bash/Python scripts, Make | Lab 01 | idempotent `make bootstrap` |
| Raw object store | S3 `wt-raw` | Lab 01 | source of truth for clips |
| Curated object store | S3 `wt-curated` | Lab 01/02 | datasets/manifests/eval slices |
| Model store | S3 `wt-models` (+ MLflow later) | Lab 01/03/05 | versioned artifacts |
| Camera catalog | DynamoDB `wt-cameras` | Lab 01 | PK `camera_id` |
| Event catalog | DynamoDB `wt-events` | Lab 01/04 | PK `event_id`, camera/time GSI |
| Analytical warehouse | DuckDB `data/warehouse/watchtower.duckdb` | Lab 02 | ELT projection of curated facts; rebuildable, never source of truth |
| Work queue | SQS `wt-frame-jobs` + DLQ | Lab 01 | maxReceiveCount=5, redrive |
| Verification | `scripts/verify.py` | Lab 01+ | exit code is evidence |

## Cross-Cutting Requirements

- **Reproducibility:** clean clone -> green `make verify`.
- **Configuration:** endpoint/resource names come from `.env`/settings.
- **Observability:** every major path emits actionable logs/metrics.
- **Privacy:** retention, masking, least data exposure, auditable access.
- **Reliability:** retries, DLQ, fallback behavior, SLO-aware decisions.
- **Traceability:** dataset -> model -> deployment -> alert linkage.

## Subarchitecture Documents

- `01-platform.md` — Lab 01 local platform and system framing
- `02-data-pipeline.md` — Lab 02 ingestion/sampling/labeling/versioning
- `03-model-development.md` — Lab 03 training/evaluation/registry
- `04-serving.md` — Lab 04 batch/real-time inference
- `05-automation.md` — Lab 05 CI/CD/CT and promotion
- `06-monitoring.md` — Lab 06 drift/alert quality/runbooks
- `07-llmops.md` — Lab 07 incident summarizer/NL query
- `08-scale-governance.md` — Lab 08 scale/privacy/audit/load test