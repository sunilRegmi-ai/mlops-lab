# ADR 0003 — Model development, tracking, and DVC versioning

- Status: Accepted
- Date: 2026-05-13
- Deciders: WatchTower platform team

## Context

Lab 02 produced a versioned dataset manifest in `wt-curated` (Floci/S3). Lab 03 must train a detector,
evaluate it with slice metrics, track experiments, and publish a promotable model artifact. The course
also needs a clear, teachable answer to "how is the dataset/model versioned?" 

## Decision

1. **DVC for data/model lineage, Floci as the DVC remote.**
   - DVC tracks the versioned dataset inputs: `data/datasets/v1/manifest.json` and
     `data/datasets/v1/splits.json` (via `.dvc` pointers).
   - `dvc.yaml` defines a two-stage pipeline: `train` → `evaluate`. Stage outputs
     (`models/.../model.json`, `evidence/train.json`, `evidence/evaluation.json`,
     `evidence/metrics.json`) are reproduced by `dvc repro` and cached.
   - `dvc.lock` pins the hashes of all dependencies, parameters and outputs; it is
     committed. The model registry stores its SHA-256 as `dvc_lock_hash`.
   - The remote is `s3://wt-dvc` on the same Floci endpoint as the application
     (`DVC_ENDPOINT_URL`), so one emulator serves both runtime state and lineage blobs.
   - `split` is intentionally outside the pipeline: it reads raw clips from S3 and
     rewrites the manifest, making it the dataset-factory boundary that produces the
     versioned inputs rather than a reproducible stage.

2. **MLflow for experiment tracking.**
   - File-based tracking URI (`./mlruns`) for local/docker runs.
   - Each training run logs params (dataset version, split seed, backend, git commit), metrics, and artifacts.

3. **Hybrid training backend.**
   - `baseline`: deterministic centroid classifier over curated frames (CPU, CI-safe, no GPU).
   - `ultralytics`: YOLOv8n fine-tuning path for real frames/GPU.
   - `auto` selects ultralytics when available, otherwise baseline.

4. **Deterministic clip-level splits.**
   - Split by clip (not frame) to prevent leakage.
   - Stable hash assignment by `seed:camera_id:clip_id`; stratification signal includes camera and day/night.

5. **Promotion gate.**
   - Register only when evaluation gate passes.
   - Registry records model hash, DVC lock hash, run ID, dataset version, and alias (`staging`/`production`).

## Consequences

- Reproducibility is demonstrable: `dvc repro` is a no-op when nothing changed, re-runs
  only affected stages when a parameter/dependency changes, and `dvc pull` restores the
  promoted artifact by hash.
- Baseline keeps `make verify` green without GPU; ultralytics proves the real training path.
- One S3 endpoint (Floci) keeps the lab small: `wt-raw`/`wt-curated`/`wt-models` hold
  runtime state and `wt-dvc` holds content-addressed lineage blobs.
- Parameter changes must go through `params.yaml` for `dvc repro` to see them; `make
  train`/`make evaluate` still read `.env` for manual runs.
- The synthetic 1x1 PPM dataset means baseline metrics are not a proxy for real detector
  quality.
