# Lab 03 Reference Solution — Notes

This reference extends Lab 02 with deterministic splits, a reproducible DVC pipeline,
MLflow tracking, evaluation gates, and a model registry.

## What it implements

- **Splits**: deterministic clip-level train/val/test assignment with a content hash.
- **DVC pipeline**: `dvc.yaml` stages `train` → `evaluate` over the DVC-versioned
  `data/datasets/v1/{manifest,splits}.json`; `dvc.lock` pins the resulting hashes.
- **Training**: `baseline` CPU backend (default) or `ultralytics` YOLOv8n; each run logs
  params/metrics/artifacts to MLflow.
- **Evaluation**: overall and slice metrics (day/night, camera, class) plus a promotion gate.
- **Registry**: `wt-models` record with `model_hash`, `dvc_lock_hash`, `run_id`,
  `dataset_version`, and `staging`/`production` aliases.
- **Verify**: Lab 01/02 checks plus splits, model, evaluation, registry and DVC pipeline checks.

## Run

```bash
cp .env.example .env
make up
make bootstrap
make seed
make ingest
make validate
make dvc-init
make split
make dvc-add
make dvc-repro
make dvc-push
make register
make verify
make test
```

`make pipeline` runs the same sequence from `split` onward.

## Reproducibility demo

```bash
make dvc-repro        # runs train + evaluate, writes dvc.lock
make dvc-repro        # "Data and pipelines are up to date"
rm -f models/watchtower-detector-v1/model.json
make dvc-pull         # restores the model from s3://wt-dvc
```

Changing a value in `params.yaml` (for example `split.seed`) makes `make dvc-repro`
re-run the affected stages.

## Intentional limitations

- Synthetic placeholder frames, not realistic surveillance imagery.
- `split` is not a DVC stage: it reads raw clips from S3 and refreshes the manifest, so it
  is the dataset-factory boundary that produces the versioned inputs.
- Real/public dataset ingestion should preserve the same manifest contract.
