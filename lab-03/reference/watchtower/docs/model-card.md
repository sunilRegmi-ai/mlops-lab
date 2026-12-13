# WatchTower Model Card — Detector (Lab 03)

## Model
- Name: `watchtower-detector`
- Version: `v1` (example)
- Type: object detector (person, vehicle)
- Backend: `baseline` (CPU reference) or `ultralytics` YOLOv8n (real training)

## Intended use
- Detect `person` and `vehicle` events in WatchTower CCTV frames.
- Support Lab 04 serving and Lab 05 retraining/promotion pipelines.

## Training data
- Source: Lab 02 curated dataset (`s3://wt-curated/datasets/v1/manifest.json`).
- Splits: deterministic clip-level split (`splits.json`, seed recorded).
- Labels: `person`, `vehicle` (schema version from manifest).

## Evaluation
- Metrics reported overall and by slice: `day_night`, `camera`, and class.
- Gate: minimum accuracy/macro-recall threshold and per-slice recall floor (configurable).

## Lineage / reproducibility
- DVC versions the dataset inputs (`manifest.json`, `splits.json`); the DVC remote is
  `s3://wt-dvc` on the Floci endpoint.
- `dvc.yaml` reproduces `train` → `evaluate`; `dvc.lock` pins dependency, parameter and
  output hashes and is committed.
- MLflow run records params, metrics, and artifacts.
- Registry stores `model_hash`, `dvc_lock_hash` (SHA-256 of `dvc.lock`), `run_id`, and
  `dataset_version`.

## Limitations
- Baseline backend is for deterministic local verification, not production detection quality.
- Synthetic frames are not representative of real CCTV conditions.
- Real deployment requires YOLOv8n training on real labeled frames and hardware-appropriate evaluation.

## Ethical / operational notes
- Preserve Lab 01 privacy constraints (no audio, masking policy, retention).
- Do not promote models that fail slice gates or lack provenance.
