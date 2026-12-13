# Lab 03 Tutorial — Model Development, Evaluation & Management (Docker + DVC)

**WatchTower · Chapter 3 · Model Development, Evaluation and Management**

This tutorial builds Lab 03 on top of the Lab 02 dataset factory. You will create deterministic train/val/test splits, run a **reproducible DVC pipeline** (`train` → `evaluate`), register/promote the model, and version the dataset inputs and pipeline outputs with DVC using an S3-compatible remote (Floci).

> **Docker-based only:** all commands run through Docker Compose (`make ...`). You do not need a local Python venv, DVC, or MLflow installation.

---

## 1. Learning outcomes

By the end of Lab 03 you can:

1. Turn a versioned dataset manifest into deterministic, leakage-safe train/val/test splits.
2. Train a model with reproducible parameters and log the run to MLflow.
3. Evaluate overall and slice metrics (day/night, camera, class) and apply a promotion gate.
4. Register a model artifact with provenance (dataset version, run ID, hashes, DVC lock hash).
5. Use `dvc repro` to reproduce training/evaluation and `dvc push`/`dvc pull` to restore artifacts by hash.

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
make dvc-add
make dvc-repro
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
| DVC | dataset/model lineage + pipeline | `.dvc` pointers, `dvc.yaml`, `dvc.lock` |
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

## 8. Train (pipeline stage 1)

The `train` stage in `dvc.yaml` runs `scripts/train_model.py` from the versioned
`data/datasets/v1/splits.json`. Run the whole pipeline in Step 10, or run just this stage
for debugging:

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

## 9. Evaluate and gate (pipeline stage 2)

The `evaluate` stage scores the model on all three splits and applies the promotion gate.

```bash
make evaluate
```

Outputs:
- `evidence/evaluation.json`
- `evidence/metrics.json`
- `models/watchtower-detector-v1/metrics.json`

The report includes overall + slice metrics (`per_day_night`, `per_camera`, `per_class`) and a gate decision. `make evaluate` fails if the gate fails.

---

## 10. Reproduce the pipeline with DVC

Version the dataset inputs, then let DVC run the stages and record hashes:

```bash
make dvc-add     # manifest.json + splits.json -> .dvc pointers
make dvc-repro   # runs train -> evaluate, writes dvc.lock
make dvc-push    # inputs + stage outputs -> s3://wt-dvc
```

The pipeline is defined in `dvc.yaml`:

```text
data/datasets/v1/{manifest,splits}.json     (DVC-tracked inputs)
  ├── train     -> models/.../model.json, evidence/train.json
  └── evaluate  -> evidence/evaluation.json, evidence/metrics.json,
                   models/.../metrics.json
```

What to observe:

1. The first `make dvc-repro` executes both stages and creates `dvc.lock`.
2. A second `make dvc-repro` reports that the pipeline is up to date (no work).
3. Change `split.seed` in `params.yaml` and run `make dvc-repro` again: the affected
   stages re-run because the parameter is part of the stage definition.
4. `rm -f models/watchtower-detector-v1/model.json && make dvc-pull` restores the model
   from the DVC remote.

Check:

```bash
docker compose run --rm app dvc status -c
docker compose run --rm app cat dvc.lock
```

`dvc.lock` is the hash-pinned lineage record and is committed. The registry stores its
SHA-256 as `dvc_lock_hash`.

> `split` is deliberately not a DVC stage: it reads raw clips from S3 and rewrites the
> manifest, so it is the dataset-factory boundary that produces the versioned inputs.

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
[ok] dvc      pipeline lock present, data/model cached (wt-dvc)
PASS lab-03
```

---

## 13. End-to-end one-liner (after data exists)

```bash
make dvc-init
make pipeline
make verify
```

`pipeline` runs: split -> dvc-add -> dvc-repro -> dvc-push -> register.

---

## 14. Acceptance checklist

- [ ] `make up` starts Floci + app (docker only).
- [ ] Lab 02 dataset exists (manifest + frames + labels).
- [ ] `make split` creates deterministic clip-level splits with content hash.
- [ ] `make dvc-repro` runs the `train` and `evaluate` stages and writes `dvc.lock`.
- [ ] A second `make dvc-repro` reports the pipeline is up to date.
- [ ] Changing `split.seed` in `params.yaml` re-runs the affected stages.
- [ ] `make dvc-push` versions inputs/outputs to Floci; `make dvc-pull` restores them.
- [ ] `make evaluate` produces slice metrics and a pass/fail gate.
- [ ] `make register` promotes only gated models and records hashes/run ID.
- [ ] `make verify` prints `PASS lab-03`.
- [ ] `make down` cleans up.

---

## 15. Common pitfalls

| Pitfall | Fix |
|---|---|
| Running python locally | Use `make ...` (docker-based). |
| DVC remote not reachable | `make up` starts Floci; run `make dvc-init`. |
| `dvc repro` says a `.dvc` output is already tracked | Remove stale `models/*/*.dvc`; the model is a pipeline output now (`make dvc-add` cleans these). |
| `dvc repro` skips a change you made in `.env` | Pipeline parameters live in `params.yaml`; edit there, or run `make train`/`make evaluate` manually. |
| Missing splits/manifest | Run `make ingest` then `make split`. |
| Gate fails | Inspect `evidence/evaluation.json`; adjust data/thresholds/backend. |
| Frame-level split leakage | Keep splits clip-level (`splits.py`). |
| "v1" points to different bytes | Use DVC lock hash + model hash in registry; don't trust name alone. |
| Big files in Git | Keep DVC cache/data/models ignored; push blobs to Floci (`wt-dvc`). |

---

## 16. Next step (Lab 04)

Lab 04 consumes the promoted model by hash: `dvc pull` (or registry lookup) -> load model -> serve batch/real-time inference -> benchmark latency/throughput. The DVC hash + registry record is the contract between Lab 03 and Lab 04.
