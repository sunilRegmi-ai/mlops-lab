# Lab 04 Tutorial — Model Deployment and Serving (Docker + DVC)

**WatchTower · Chapter 4 · Model Deployment and Serving**

Lab 04 consumes the Lab 03 promoted model. You pull the model by registry/DVC contract, serve predictions, run batch scoring, and benchmark latency.

> **Docker-based only.** All commands run via Docker Compose.

## Prerequisites
- Lab 03 reference completed (or run the Lab 03 pipeline first).
- Docker + Make.

## Target contract

```bash
make up
make bootstrap
make seed
make ingest
make validate
make dvc-init
make split
make train
make evaluate
make dvc-add
make dvc-push
make register
make model-pull
make batch-score
make benchmark
make verify
```

Final: `PASS lab-04`.

## What this lab proves

1. **Model is a versioned contract** — the serving path loads the production alias and verifies `model_hash`.
2. **DVC/MinIO lineage** — model artifacts can be pulled from the DVC remote.
3. **Two serving modes** — batch scoring (`batch_score.py`) and real-time API (`serve.py`).
4. **Performance evidence** — benchmark reports p50/p95 latency and throughput.

## Key commands

```bash
make model-pull    # verify production model hash (downloads from S3/DVC as needed)
make serve         # HTTP API on :8080
make batch-score   # score curated frames -> evidence/batch-score.json
make benchmark     # latency/throughput -> evidence/benchmark.json
make verify
```

## API

- `GET /health` → status + model version
- `GET /model` → model metadata + registry entry
- `POST /predict` with `{"frame_key":"frames/<camera>/<clip>_frame_001.ppm"}`

Example:

```bash
curl -s http://localhost:8080/health
curl -s -X POST http://localhost:8080/predict \
  -H 'content-type: application/json' \
  -d '{"frame_key":"frames/cam-lb-01/clip-0001_frame_001.ppm"}'
```

## Acceptance checklist

- [ ] Production model resolved from registry.
- [ ] Model hash verified.
- [ ] Prediction returns class for a curated frame.
- [ ] Batch score and benchmark evidence generated.
- [ ] `make verify` prints `PASS lab-04`.

## Next

Lab 05 automates this: CI/CD/CT retrains, evaluates, registers, and deploys only models that pass gates.
