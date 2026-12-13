# WatchTower — Lab 02 Reference

Reference implementation for **Lab 02: Data Ingestion and Dataset Factory**. Builds on Lab 01 platform contracts and adds deterministic raw->curated data processing, dataset manifest/provenance, and quality validation.

## What this adds over Lab 01

- Deterministic ingestion/sampling from raw clip metadata to curated frames/labels
- Versioned dataset manifest in `wt-curated` (Lab 03 contract)
- Machine-readable quality report
- DuckDB analytical warehouse built with ELT (load curated facts, transform in SQL)
- Extended `make verify` with Lab 02 checks

## Quick start (synthetic default)

```bash
cp .env.example .env
make up
make bootstrap
make seed
make ingest
make validate
make warehouse
make verify
```

Expected final line: `PASS lab-02`.

## RTSP hybrid path (Raspberry Pi camera)

```bash
# .env
WT_SOURCE_MODE=rtsp
WT_RTSP_SOURCES=cam-lb-01=rtsp://<pi-ip>:8554/cam
WT_RTSP_TRANSPORT=tcp
WT_RTSP_CLIP_SECONDS=5

make up
make bootstrap
make seed      # seeds camera catalog; skips synthetic clips in rtsp mode
make capture   # ffmpeg captures clip metadata into wt-raw
make ingest
make validate
make warehouse
make verify
```

Expected final line: `PASS lab-02`. Raw clip metadata is stored in `wt-raw`; local MP4 segments go to `WT_RTSP_OUTPUT_DIR` (gitignored).

## Commands

| Command | Purpose |
|---|---|
| `make up` | Start Floci + wait for readiness |
| `make bootstrap` | Create idempotent Lab 01 resources |
| `make seed` | Deterministic 3 cameras; synthetic clips in default mode |
| `make capture` | Capture RTSP clips/metadata into `wt-raw` (RTSP mode) |
| `make ingest` | Generate curated frames/labels + manifest from raw clips |
| `make validate` | Write `evidence/quality-report.json` and S3 quality report |
| `make warehouse` | Load curated facts into DuckDB and write `evidence/warehouse-report.json` |
| `make manifest` | Rebuild manifest from curated objects |
| `make verify` | Lab 01 + Lab 02 acceptance checks |
| `make test` | Unit tests (moto, no Docker required) |
| `make lint` | Ruff checks |
| `make down` | Teardown resources + stop emulator |

## Lab 02 outputs

- Curated frames: `s3://wt-curated/frames/<camera>/<clip>_frame_XXX.ppm`
- Curated labels: `s3://wt-curated/labels/<camera>/<clip>_frame_XXX.json`
- Manifest: `s3://wt-curated/datasets/v1/manifest.json`
- Quality report: `s3://wt-curated/datasets/v1/quality-report.json` and `evidence/quality-report.json`
- Warehouse: `data/warehouse/watchtower.duckdb` and `evidence/warehouse-report.json`

## ELT and the warehouse

`wt-raw` and `wt-curated` are **lake** zones: they remain the source of truth.
`make warehouse` adds the **ELT** step — label JSON and the manifest are loaded
into DuckDB, then transformed by SQL views:

- `v_labels_per_camera_class` — frames per camera and class
- `v_class_share` — class mix with percentages
- `v_frames_per_clip` — sampling coverage per clip
- `v_manifest_vs_facts` — manifest counts vs warehouse rows
- `v_label_source_mix` — synthetic vs derived labels

The DuckDB file is gitignored and rebuildable, so it is a disposable OLAP
projection rather than a second source of truth. Compare with `make ingest`,
which is ETL-shaped: it transforms raw clips before publishing curated data.

## Design notes

- **Hybrid source mode**: `WT_SOURCE_MODE=synthetic` is default and deterministic; `WT_SOURCE_MODE=rtsp` captures real Raspberry Pi clips via ffmpeg.
- **Same downstream contract**: RTSP capture writes raw clip metadata to `wt-raw`; `ingest/validate/verify` consume the same manifest contract.
- **No ffmpeg/OpenCV required for synthetic default**: ffmpeg is only required for `make capture`.
- **Manifest is contract**: Lab 03 should consume manifest, not ad hoc paths.
- **Idempotent/deterministic**: reruns produce same keys/counts for same synthetic seed/settings.
- **Thin adapters**: RTSP logic in `rtsp.py`; ingestion/sampling/dataset/validation remain focused; `config.py` remains only env reader.