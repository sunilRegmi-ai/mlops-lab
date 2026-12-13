# Lab 02 Subarchitecture — Data Ingestion and Dataset Factory (Planned)

## Status

- **Lab:** 02 — Data Engineering for ML Systems
- **State:** planned
- **Depends on:** Lab 01 platform/resources

## Goal

Ingest camera footage/frames, sample and label data, validate quality, and publish versioned datasets with provenance.

## Planned Components

| Component | Planned tech | Output |
|---|---|---|
| Ingestion worker | Python + SQS consumer | clip/frame objects in `wt-raw` |
| Sampling | Python/OpenCV/ffmpeg *(as needed)* | sampled frames in `wt-curated` |
| Labeling workflow | Label format + guidelines | labeled dataset records |
| Data validation | schema/stats checks | quality report, quarantine/fail signals |
| Analytical warehouse | DuckDB ELT: load curated JSON, SQL views | local DB + analytical report |
| Dataset versioning | manifest files / DVC-style metadata | versioned dataset with provenance/licence |

## Interfaces

- **Input:** `wt-frame-jobs`, camera metadata in `wt-cameras`.
- **Output:** curated dataset manifests in `wt-curated`, quality/evidence reports in `docs/` or `evidence/`.
- **Downstream:** Lab 03 training consumes versioned dataset manifests.

## Storage model: lake first, warehouse as a projection

- `wt-raw` and `wt-curated` are S3 object-store **lake** zones. They are the
  system of record and are never rewritten in place.
- `make warehouse` performs the **ELT** half of the pipeline: curated label
  JSON and the manifest are loaded into DuckDB first, then transformed by SQL
  views (`v_labels_per_camera_class`, `v_class_share`, `v_frames_per_clip`,
  `v_manifest_vs_facts`).
- The DuckDB file (`data/warehouse/watchtower.duckdb`) is disposable and
  gitignored. It demonstrates schema-on-write/OLAP access without becoming a
  second source of truth; delete it and rebuild from `wt-curated`.
- Contrast with `make ingest`, which is ETL-shaped: it transforms raw clips
  into curated frames/labels before they are published.

## Acceptance Evidence (target)

- Versioned dataset + quality report.
- `make verify` includes data checks and provenance validation.