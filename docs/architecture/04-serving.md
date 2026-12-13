# Lab 04 Subarchitecture — Model Deployment and Serving

## Status

- **Lab:** 04 — Model Deployment and Serving
- **State:** reference implemented (Docker-based)
- **Depends on:** Lab 03 promoted model + registry

## Goal

Serve the promoted model through batch and real-time interfaces with hash verification and latency evidence.

## Components

| Component | Tech | Output |
|---|---|---|
| Model pull | registry + DVC/MinIO + S3 fallback | verified local model |
| Batch scoring | Python script | `evidence/batch-score.json` |
| Real-time API | stdlib HTTP server | `/health`, `/model`, `/predict` |
| Benchmark | Python script | `evidence/benchmark.json` (p50/p95/rps) |

## Interfaces

- **Input:** production registry entry in `wt-models`, model artifact, curated frames.
- **Output:** prediction responses, batch/benchmark evidence.
- **Downstream:** Lab 05 automates retrain/build/deploy; Lab 06 monitors latency/drift.

## Acceptance Evidence

- `make verify` → `PASS lab-04`
- Prediction + benchmark evidence produced for promoted model hash
