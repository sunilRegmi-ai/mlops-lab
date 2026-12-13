# WatchTower — Lab 04 Reference

Reference implementation for **Lab 04: Model Deployment and Serving**. Builds on Lab 03: it pulls the promoted model (registry + DVC/MinIO), serves predictions, and benchmarks latency/throughput.

## Docker-based only

All commands run through Docker Compose.

## Quick start

```bash
cp .env.example .env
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

Expected: `PASS lab-04`.

## Serve API

```bash
make serve
# GET  http://localhost:8080/health
# GET  http://localhost:8080/model
# POST http://localhost:8080/predict  {"frame_key":"frames/<camera>/<clip>_frame_001.ppm"}
```

## Contract

- Input: promoted model from `wt-models` registry (hash-verified)
- Outputs: batch scores (`evidence/batch-score.json`), benchmark (`evidence/benchmark.json`)
- DVC/MinIO provides the versioned model artifact lineage from Lab 03
