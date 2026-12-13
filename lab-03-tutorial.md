# Lab 03 Tutorial — Model Development, Evaluation & Management (Docker + DVC)

**WatchTower · Chapter 3 · Model Development, Evaluation and Management**

This tutorial builds Lab 03 on top of the Lab 02 dataset factory. You will create deterministic train/val/test splits, train a tracked model, evaluate it with slice metrics, register/promote it, and version the data/model artifacts with **DVC** using an S3-compatible remote (Floci by default; MinIO optional) for DVC storage.

> **Docker-based only:** all commands run through Docker Compose (`make ...`). You do not need a local Python venv, DVC, or MLflow installation.

---

## 1. Learning outcomes

By the end of Lab 03 you can:

1. Turn a versioned dataset manifest into deterministic, leakage-safe train/val/test splits.
2. Train a model with reproducible parameters and log the run to MLflow.
3. Evaluate overall and slice metrics (day/night, camera, class) and apply a promotion gate.
4. Register a model artifact with provenance (dataset version, run ID, hashes, DVC lock hash).
5. Use DVC + S3 remote to version datasets/models and restore them by hash.

---

## 2. Prerequisites

- Lab 02 complete (`PASS lab-02` or the Lab 02 data pipeline available).
- Docker Engine + Compose v2, Make.
- ~2 GB free disk for images/containers/artifacts.

Optional (not required for the default path):
- GPU + real labeled frames for `WT_TRAIN_BACKEND=ultralytics` (YOLOv8n).

---

## 3. Target contract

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
make verify
make down
```

Final gate: `make verify` exits 0 and prints `PASS lab-03`.

---

## 4. Architecture

| Component | Role | Output |
|---|---|---|
| Floci (`:4566`) | AWS emulator (S3/SQS/DynamoDB/Logs) | runtime buckets/tables/queues |
| Floci S3 (`:4566`) | DVC remote (S3-compatible) | content-addressed data/model blobs (`wt-dvc`) |
| DVC | dataset/model lineage | `.dvc` files + `dvc.lock` hashes |
| MLflow | experiment tracking | params/metrics/artifacts in `mlruns/` |
| Baseline trainer | deterministic CPU model | `models/<name>-<version>/model.json` |
| Registry | promotion record in `wt-models` | version, hash, run ID, DVC hash |

### Why an S3-compatible DVC remote?

DVC needs a real S3-compatible object store for push/pull. This reference defaults to **Floci** (already used by the lab) so it runs with one emulator. For stronger isolation, point `DVC_ENDPOINT_URL` to **MinIO** and use a dedicated `wt-dvc` bucket. This separates **runtime state** (queues/tables/app buckets) from **lineage storage** (versioned DVC blobs).

---

## 5. Setup

```bash
cd lab/lab-03/reference/watchtower
cp .env.example .env
make up
make bootstrap
make seed
make ingest
make validate
```

This reproduces the Lab 02 dataset (manifest + curated frames/labels) inside Docker.

---

## 6. Initialize DVC

```bash
make dvc-init
make dvc-status
```

What this does:
- `dvc init --no-scm -f` (safe inside this reference folder)
- configures remote `storage` -> `s3://wt-dvc/watchtower`
- sets `endpointurl` to the configured S3 endpoint (Floci by default) and credentials

Check:

```bash
docker compose run --rm app dvc remote list
docker compose run --rm app cat .dvc/config
```

---

## 7. Create deterministic splits

```bash
make split
```

Outputs:
- `s3://wt-curated/datasets/v1/splits.json`
- `data/datasets/v1/splits.json` (local, DVC-trackable)
- `evidence/splits.json`

Rules:
- split by **clip**, not frame (prevents leakage)
- deterministic assignment from `WT_SPLIT_SEED`
- every split non-empty
- content hash recorded

Inspect:

```bash
docker compose run --rm app python -c "import json; d=json.load(open('data/datasets/v1/splits.json')); print(d['counts'], d['content_hash'])"
```

---

## 8. Train (tracked)

```bash
make train
```

Default backend is `baseline` (CPU, deterministic). It trains a small centroid model over the curated frame pixels and logs to MLflow.

Outputs:
- `models/watchtower-detector-v1/model.json`
- `evidence/train.json` (run ID, params, val metrics)
- `mlruns/` (MLflow file store)

Optional real training:

```bash
# on a machine with ultralytics + real frames/GPU
WT_TRAIN_BACKEND=ultralytics make train
```

---

## 9. Evaluate and gate

```bash
make evaluate
```

Outputs:
- `evidence/evaluation.json`
- `evidence/metrics.json`
- `models/watchtower-detector-v1/metrics.json`

The report includes overall + slice metrics (`per_day_night`, `per_camera`, `per_class`) and a gate decision. `make evaluate` fails if the gate fails.

---

## 10. Version with DVC and push

```bash
make dvc-add
make dvc-push
```

This tracks:
- `data/datasets/v1/manifest.json`
- `data/datasets/v1/splits.json`
- `models/watchtower-detector-v1/model.json`

Check:

```bash
docker compose run --rm app dvc status -c
docker compose run --rm app ls -la data/datasets/v1/*.dvc models/watchtower-detector-v1/*.dvc dvc.lock
```

`dvc.lock` is the hash-pinned lineage record. The registry stores its hash.

---

## 11. Register and promote

```bash
make register
```

`register` refuses to promote when the evaluation gate failed. On success it:
- uploads model + model card + metrics to `s3://wt-models/...`
- writes registry record with `model_hash`, `dvc_lock_hash`, `run_id`, `dataset_version`
- sets aliases `staging` and `production` to the version

Evidence:
- `evidence/registry.json`
- `models/watchtower-detector-v1/model-card.json`

---

## 12. Verify

```bash
make verify
```

Expected:

```text
[ok] ... Lab 01/02 checks ...
[ok] lab03    splits ...
[ok] lab03    model ...
[ok] lab03    evaluation passed ...
[ok] lab03    registry production -> v1 hash ok
[ok] dvc      initialized, remote configured, lock present (wt-dvc)
PASS lab-03
```

---

## 13. End-to-end one-liner (after data exists)

```bash
make dvc-init
make pipeline
make verify
```

`pipeline` runs: split -> train -> evaluate -> dvc-add -> dvc-push -> register.

---

## 14. Acceptance checklist

- [ ] `make up` starts Floci + MinIO + app (docker only).
- [ ] Lab 02 dataset exists (manifest + frames + labels).
- [ ] `make split` creates deterministic clip-level splits with content hash.
- [ ] `make train` logs an MLflow run and writes model artifact.
- [ ] `make evaluate` produces slice metrics and a pass/fail gate.
- [ ] `make dvc-add && make dvc-push` versions artifacts to MinIO.
- [ ] `make register` promotes only gated models and records hashes/run ID.
- [ ] `make verify` prints `PASS lab-03`.
- [ ] `make down` cleans up.

---

## 15. Common pitfalls

| Pitfall | Fix |
|---|---|
| Running python locally | Use `make ...` (docker-based). |
| DVC remote not reachable | Check `make up` started MinIO; run `make dvc-init`. |
| Missing splits/manifest | Run `make ingest` then `make split`. |
| Gate fails | Inspect `evidence/evaluation.json`; adjust data/thresholds/backend. |
| Frame-level split leakage | Keep splits clip-level (`splits.py`). |
| "v1" points to different bytes | Use DVC lock hash + model hash in registry; don't trust name alone. |
| Big files in Git | Keep DVC cache/data/models ignored; push blobs to MinIO. |

---

## 16. Next step (Lab 04)

Lab 04 consumes the promoted model by hash: `dvc pull` (or registry lookup) -> load model -> serve batch/real-time inference -> benchmark latency/throughput. The DVC hash + registry record is the contract between Lab 03 and Lab 04.
