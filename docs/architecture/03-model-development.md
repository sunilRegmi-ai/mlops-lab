# Lab 03 Subarchitecture — Model Development and Evaluation

## Status

- **Lab:** 03 — Model Development, Evaluation and Management
- **State:** reference implemented (Docker-based)
- **Depends on:** Lab 02 versioned dataset manifest

## Goal

Train/evaluate a detector with tracked experiments, DVC-versioned artifacts, and a promotable model record.

## Components

| Component | Tech | Output |
|---|---|---|
| DVC remote | MinIO (`s3://wt-dvc`) | content-addressed dataset/model blobs |
| Dataset split | Python (`splits.py`) | `datasets/v1/splits.json` (clip-level, deterministic) |
| Training | baseline centroid (default) / YOLOv8n ultralytics (optional) | model artifact |
| Experiment tracking | MLflow (file store) | params, metrics, artifacts, run ID |
| Evaluation | slice metrics (day/night, camera, class) | evaluation report + gate |
| Registry | S3 manifest in `wt-models` | model hash, DVC lock hash, run ID, production alias |

## Interfaces

- **Input:** `s3://wt-curated/datasets/v1/manifest.json` (+ curated frames/labels).
- **Output:** `splits.json`, `models/<name>-<version>/model.json`, MLflow run, `evidence/evaluation.json`, registry entry in `wt-models`.
- **Downstream:** Lab 04 pulls promoted model by registry hash / DVC.

## Acceptance Evidence

- `make verify` → `PASS lab-03`
- `dvc.lock` pins manifest/splits/model hashes
- Registry production alias points to a hash-verified model
