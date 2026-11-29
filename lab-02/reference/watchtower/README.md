# WatchTower — Lab 02 Reference

Reference implementation for **Lab 02: Data Ingestion and Dataset Factory**. Builds on Lab 01 platform contracts and adds deterministic raw->curated data processing, dataset manifest/provenance, and quality validation.

## What this adds over Lab 01

- Deterministic ingestion/sampling from raw clip metadata to curated frames/labels
- Versioned dataset manifest in `wt-curated` (Lab 03 contract)
- Machine-readable quality report
- Extended `make verify` with Lab 02 checks

## Quick start

```bash
cp .env.example .env
make up
make bootstrap
make seed
make ingest
make validate
make verify
```

Expected final line: `PASS lab-02`.

## Commands

| Command | Purpose |
|---|---|
| `make up` | Start Floci + wait for readiness |
| `make bootstrap` | Create idempotent Lab 01 resources |
| `make seed` | Deterministic 3 cameras + 5 clips in raw/catalog |
| `make ingest` | Generate deterministic curated frames/labels + manifest |
| `make validate` | Write `evidence/quality-report.json` and S3 quality report |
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

## Design notes

- **No ffmpeg/OpenCV required**: scaffold generates tiny deterministic PPM frames from clip metadata.
- **Manifest is contract**: Lab 03 should consume manifest, not ad hoc paths.
- **Idempotent/deterministic**: reruns produce same keys/counts for same seed.
- **Thin adapters**: new logic in `ingestion.py`, `sampling.py`, `dataset.py`, `validation.py`; `config.py` remains only env reader.