# Lab 03 Subarchitecture — Model Development and Evaluation (Planned)

## Status

- **Lab:** 03 — Model Development, Evaluation and Management
- **State:** planned
- **Depends on:** Lab 02 versioned datasets

## Goal

Train/evaluate a detector with tracked experiments and produce a promotable model artifact.

## Planned Components

| Component | Planned tech | Output |
|---|---|---|
| Training | YOLOv8n / lightweight detector | trained model weights |
| Experiment tracking | MLflow | params, metrics, artifacts, run IDs |
| Evaluation | slice metrics (day/night/site/camera) | evaluation report |
| Model packaging | artifact manifest + metadata | model in `wt-models` |

## Interfaces

- **Input:** curated dataset manifest from `wt-curated`.
- **Output:** model artifact in `wt-models`, experiment record, slice metrics.
- **Downstream:** Lab 04 serving loads promoted model; Lab 05 automates retraining/promotion.

## Acceptance Evidence (target)

- Model + experiment record + slice metrics; reproducible training command.