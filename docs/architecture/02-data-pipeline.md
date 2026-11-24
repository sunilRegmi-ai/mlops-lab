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
| Dataset versioning | manifest files / DVC-style metadata | versioned dataset with provenance/licence |

## Interfaces

- **Input:** `wt-frame-jobs`, camera metadata in `wt-cameras`.
- **Output:** curated dataset manifests in `wt-curated`, quality/evidence reports in `docs/` or `evidence/`.
- **Downstream:** Lab 03 training consumes versioned dataset manifests.

## Acceptance Evidence (target)

- Versioned dataset + quality report.
- `make verify` includes data checks and provenance validation.