# Lab 04 Subarchitecture — Deployment and Serving (Planned)

## Status

- **Lab:** 04 — Model Deployment and Serving
- **State:** planned
- **Depends on:** Lab 01 platform, Lab 03 model artifact

## Goal

Serve detections in batch and real-time modes with measurable latency/throughput and reliability controls.

## Planned Components

| Component | Planned tech | Output |
|---|---|---|
| Batch scorer | Python job/container | batch event outputs |
| Real-time API | FastAPI/Uvicorn or equivalent | inference endpoint |
| Event writer | DynamoDB/SQS adapters | event records and downstream notifications |
| Benchmark | load/latency script | latency/throughput report |

## Interfaces

- **Input:** model from `wt-models`, frames/jobs from `wt-raw`/`wt-frame-jobs`.
- **Output:** events in `wt-events`, alerts/jobs downstream.
- **Downstream:** Lab 05 CI/CD; Lab 06 monitoring/SLOs.

## Acceptance Evidence (target)

- Latency/throughput benchmark under budget; service health checks.