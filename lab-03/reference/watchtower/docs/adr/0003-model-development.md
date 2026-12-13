# ADR 0003 — Model development, tracking, and DVC versioning

- Status: Accepted
- Date: 2026-05-13
- Deciders: WatchTower platform team

## Context

Lab 02 produced a versioned dataset manifest in `wt-curated` (Floci/S3). Lab 03 must train a detector,
evaluate it with slice metrics, track experiments, and publish a promotable model artifact. The course
also needs a clear, teachable answer to "how is the dataset/model versioned?" 

## Decision

1. **DVC for data/model lineage, MinIO as the DVC remote.**
   - DVC tracks `data/datasets/v1/manifest.json`, `data/datasets/v1/splits.json`, and the trained model artifact.
   - MinIO (`s3://wt-dvc`) stores DVC content-addressed objects. Floci remains the application AWS emulator.
   - `dvc.lock` pins hashes; the model registry stores the DVC lock hash.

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

- Reproducibility is demonstrable: `dvc pull` + registry hash verifies the promoted artifact.
- Baseline keeps `make verify` green without GPU; ultralytics proves the real training path.
- Two S3 endpoints (Floci + MinIO) add small cognitive load but separate runtime state from lineage storage.
- The synthetic 1x1 PPM dataset means baseline metrics are not a proxy for real detector quality.
