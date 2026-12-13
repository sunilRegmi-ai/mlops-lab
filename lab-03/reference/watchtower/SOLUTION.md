# Lab 02 Reference Solution — Notes

This reference extends Lab 01 with a deterministic data-ingestion/dataset-factory scaffold.

## What it implements

- **Ingestion**: reads raw clip metadata from `wt-raw` and enqueues frame jobs.
- **Sampling**: generates deterministic tiny PPM frames and JSON labels in `wt-curated` (no ffmpeg/OpenCV dependency).
- **Dataset manifest**: versioned manifest with counts, classes, provenance (`datasets/v1/manifest.json`).
- **Quality report**: machine-readable validation report in S3 and `evidence/quality-report.json`.
- **Verify**: runs Lab 01 checks plus Lab 02 manifest/object/quality checks; exits 0 on pass.

## Run

```bash
cp .env.example .env
make up
make bootstrap
make seed
make ingest
make validate
make verify
make test
```

## Intentional limitations

- Synthetic placeholder frames/labels, not realistic surveillance imagery.
- No train/val/test split yet.
- No statistical drift/profile checks yet; schema/count/provenance checks only.
- Real/public dataset ingestion should preserve the same manifest contract.