# WatchTower — Lab 03 Reference

Reference implementation for **Lab 03: Model Development, Evaluation and Management**. Builds on Lab 02 and adds deterministic splits, experiment tracking (MLflow), model evaluation gates, a simple model registry, and **DVC** versioning backed by an S3-compatible remote (Floci by default; MinIO optional).

## Docker-based only

All commands run through Docker Compose. You do not need local Python, DVC, or MLflow installed — only Docker + Make.

## What this adds over Lab 02

- Deterministic clip-level train/val/test splits (`splits.json`, leakage-safe)
- Training backends: `baseline` (CPU, deterministic) and `ultralytics` (YOLOv8n, optional)
- MLflow experiment tracking (params/metrics/artifacts)
- Slice evaluation (overall + day/night + camera + class) with promotion gate
- Model registry in `wt-models` (hash, run ID, dataset version, DVC lock hash, aliases)
- DVC pipeline/artifact tracking with MinIO as S3 remote

## Architecture (local)

| Service | Role |
|---|---|
| Floci (`:4566`) | AWS emulator for S3/SQS/DynamoDB/Logs (app runtime state) |
| S3 DVC remote (`wt-dvc`) | Versioned data/model lineage (Floci by default; switch to MinIO via `DVC_ENDPOINT_URL`) |
| app | Python runner container (boto3, DVC, MLflow, pytest) |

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
make verify
```

Or after the Lab 02 data steps:

```bash
make dvc-init
make pipeline
make verify
```

Expected final line: `PASS lab-03`.

## DVC

```bash
make dvc-init      # init DVC (no-scm) + configure MinIO remote
make dvc-add       # track manifest/splits/model
make dvc-push      # push tracked artifacts to MinIO
make dvc-status
make dvc-pull      # restore tracked artifacts from MinIO
```

Tracked artifacts:
- `data/datasets/v1/manifest.json`
- `data/datasets/v1/splits.json`
- `models/watchtower-detector-v1/model.json`

The registry stores the `dvc.lock` hash and model SHA-256 so Lab 04 can pull/verify the promoted model.

## Commands

| Command | Purpose |
|---|---|
| `make up` | Start Floci + MinIO + app container |
| `make bootstrap` | Create idempotent AWS resources in Floci |
| `make seed` | Seed cameras/clips |
| `make ingest` | Build curated frames/labels/manifest |
| `make validate` | Quality report |
| `make dvc-init` | Configure DVC remote (MinIO) |
| `make split` | Deterministic train/val/test split |
| `make train` | Train + log MLflow run |
| `make evaluate` | Slice metrics + gate |
| `make register` | Register/promote model if gate passes |
| `make verify` | Lab 01+02+03 acceptance checks |
| `make test` | Unit tests (mocked) |
| `make down` | Tear down |

## Notes

- Default backend is `WT_TRAIN_BACKEND=baseline` so CI/local verification is fast and deterministic.
- For real YOLOv8n training, install optional deps (`pip install -e '.[train]'`) and set `WT_TRAIN_BACKEND=ultralytics` on a machine with suitable frames/GPU.
- No large/raw datasets or DVC cache are committed; DVC remote holds versioned blobs.
