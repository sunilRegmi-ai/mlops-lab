# WatchTower — Lab 03 Reference

Reference implementation for **Lab 03: Model Development, Evaluation and Management**. Builds on Lab 02 and adds deterministic splits, experiment tracking (MLflow), model evaluation gates, a simple model registry, and a **DVC pipeline** (`train` → `evaluate`) with an S3-compatible remote (Floci by default).

## Docker-based only

All commands run through Docker Compose. You do not need local Python, DVC, or MLflow installed — only Docker + Make.

## What this adds over Lab 02

- Deterministic clip-level train/val/test splits (`splits.json`, leakage-safe)
- Training backends: `baseline` (CPU, deterministic) and `ultralytics` (YOLOv8n, optional)
- MLflow experiment tracking (params/metrics/artifacts)
- Slice evaluation (overall + day/night + camera + class) with promotion gate
- Model registry in `wt-models` (hash, run ID, dataset version, DVC lock hash, aliases)
- A real DVC pipeline (`dvc.yaml`): versioned dataset inputs → `train` → `evaluate`, with `dvc.lock` committed

## Architecture (local)

| Service | Role |
|---|---|
| Floci (`:4566`) | AWS emulator for S3/SQS/DynamoDB/Logs (app runtime state) |
| S3 DVC remote (`wt-dvc`) | Content-addressed dataset/model lineage on the same Floci endpoint |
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
make dvc-add
make dvc-repro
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

## DVC pipeline

`dvc.yaml` defines two stages over the versioned dataset inputs:

```text
data/datasets/v1/{manifest,splits}.json  (DVC-tracked inputs)
        │
        ├── train      → models/watchtower-detector-v1/model.json
        │                 evidence/train.json
        └── evaluate   → evidence/evaluation.json
                         evidence/metrics.json  (metric)
                         models/watchtower-detector-v1/metrics.json
```

```bash
make dvc-init      # init DVC (no-scm) + configure the Floci S3 remote
make split         # dataset factory: rewrites manifest + splits
make dvc-add       # version the dataset inputs (manifest/splits .dvc pointers)
make dvc-repro     # run the pipeline; writes/updates dvc.lock
make dvc-push      # push inputs + stage outputs to s3://wt-dvc
make dvc-pull      # restore inputs + cached stage outputs from the remote
make dvc-status    # local/remote status
```

What students should observe:

- The first `make dvc-repro` runs `train` then `evaluate` and creates `dvc.lock`.
- A second `make dvc-repro` prints that the pipeline is up to date (no work).
- Editing a `params.yaml` value used by a stage (for example `split.seed`) re-runs that
  stage and the ones downstream of it.
- Deleting `models/.../model.json` and running `make dvc-pull` restores it from `wt-dvc`.

`split` is deliberately **not** a DVC stage: it reads raw clips from S3 and rewrites the
manifest as a side effect, so it is the dataset-factory boundary that produces the
versioned inputs. DVC reproduces everything downstream of that boundary.

`dvc.lock` is committed; the model registry stores its SHA-256 as `dvc_lock_hash`.
Run artifacts (`evidence/train.json`, `evidence/evaluation.json`) are DVC outputs and are
gitignored — `make dvc-pull` restores them. `evidence/metrics.json` is a DVC metric and
stays committed (small and diffable), so it is not part of a `dvc pull`.

## Commands

| Command | Purpose |
|---|---|
| `make up` | Start Floci + app container |
| `make bootstrap` | Create idempotent AWS resources in Floci |
| `make seed` | Seed cameras/clips |
| `make ingest` | Build curated frames/labels/manifest |
| `make validate` | Quality report |
| `make dvc-init` | Configure the DVC remote (`s3://wt-dvc` on Floci) |
| `make split` | Deterministic train/val/test split |
| `make dvc-add` | Version dataset inputs with DVC |
| `make dvc-repro` | Reproduce `train` → `evaluate` |
| `make train` | Train only (manual/debug; same as the `train` stage) |
| `make evaluate` | Evaluate only (manual/debug; same as the `evaluate` stage) |
| `make register` | Register/promote model if gate passes |
| `make verify` | Lab 01+02+03 acceptance checks |
| `make test` | Unit tests (mocked) |
| `make down` | Tear down |

## Notes

- Default backend is `WT_TRAIN_BACKEND=baseline` so CI/local verification is fast and deterministic.
- For real YOLOv8n training, install optional deps (`pip install -e '.[train]'`) and set `WT_TRAIN_BACKEND=ultralytics` on a machine with suitable frames/GPU.
- No large/raw datasets or DVC cache are committed; the DVC remote holds versioned blobs.
- `dvc.lock` **is** committed: it pins every dependency/output hash for the pipeline.
- `dvc.yaml` stages read `params.yaml`; `make train`/`make evaluate` without DVC use `.env`.
