SHELL := /bin/bash
COMPOSE ?= docker compose
APP ?= app
ENDPOINT ?= http://localhost:4566

-include .env
export

.DEFAULT_GOAL := help

.PHONY: help up wait down bootstrap seed capture ingest validate manifest split train evaluate register dvc-init dvc-remote dvc-push dvc-pull dvc-status verify test lint fmt clean shell

help: ## show this help
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_.-]+:.*?## / {printf "  \033[1m%-14s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

.env:
	@cp .env.example .env
	@echo "created .env from .env.example"

up: .env ## start local cloud (Floci) and app container
	$(COMPOSE) up -d --build
	@$(MAKE) --no-print-directory wait

wait: ## block until Floci S3 answers
	@printf "waiting for floci "
	@for _ in $$(seq 1 40); do \
		if $(COMPOSE) exec -T floci curl -sf http://localhost:4566/ >/dev/null 2>&1; then \
			echo "ready"; exit 0; \
		fi; \
		printf "."; sleep 2; \
	done; \
	echo " timed out"; exit 1

shell: .env ## open a shell in the app container
	$(COMPOSE) run --rm $(APP) bash

down: ## remove resources and stop services
	-$(COMPOSE) run --rm $(APP) bash infra/teardown.sh
	$(COMPOSE) down -v
	@echo "stack down"

bootstrap: .env ## create AWS resources (idempotent)
	$(COMPOSE) run --rm $(APP) bash infra/bootstrap.sh

seed: .env ## deterministic camera and clip data
	$(COMPOSE) run --rm $(APP) python scripts/seed_cameras.py

capture: .env ## capture RTSP clips/metadata into wt-raw (hybrid mode)
	$(COMPOSE) run --rm $(APP) python scripts/capture_rtsp.py

ingest: .env ## ingest/sample raw clips into curated frames/labels/manifest
	$(COMPOSE) run --rm $(APP) python scripts/ingest_frames.py

validate: .env ## run dataset quality checks and write quality report
	$(COMPOSE) run --rm $(APP) python scripts/validate_dataset.py --output evidence/quality-report.json

manifest: .env ## rebuild dataset manifest from curated objects
	$(COMPOSE) run --rm $(APP) python scripts/build_dataset_manifest.py

split: .env ## create deterministic train/val/test splits
	$(COMPOSE) run --rm $(APP) python scripts/make_splits.py

train: .env ## train model and log MLflow run
	$(COMPOSE) run --rm $(APP) python scripts/train_model.py

evaluate: .env ## evaluate model and apply quality gates
	$(COMPOSE) run --rm $(APP) python scripts/evaluate_model.py

register: .env ## register/promote model if gates pass
	$(COMPOSE) run --rm $(APP) python scripts/register_model.py

dvc-init: .env ## initialize DVC and configure S3 remote (idempotent)
	$(COMPOSE) run --rm $(APP) bash scripts/dvc_setup.sh

dvc-status: .env ## show DVC status
	$(COMPOSE) run --rm $(APP) bash -lc 'dvc status || true; echo "---"; dvc remote list || true'

dvc-push: .env ## push DVC-tracked data/models to S3 remote
	$(COMPOSE) run --rm $(APP) bash -lc 'dvc push -r $${DVC_REMOTE_NAME:-storage}'

dvc-pull: .env ## pull DVC-tracked data/models from S3 remote
	$(COMPOSE) run --rm $(APP) bash -lc 'dvc pull -r $${DVC_REMOTE_NAME:-storage}'

dvc-add: .env ## add Lab 03 artifacts to DVC
	$(COMPOSE) run --rm $(APP) bash -lc 'set -e; dvc add data/datasets/$${WT_DATASET_VERSION:-v1}/manifest.json data/datasets/$${WT_DATASET_VERSION:-v1}/splits.json models/$${WT_MODEL_NAME:-watchtower-detector}-$${WT_MODEL_VERSION:-v1}/model.json; echo "dvc tracked"'

dvc-repro: .env ## reproduce DVC pipeline (when dvc.yaml stages are used)
	$(COMPOSE) run --rm $(APP) bash -lc 'dvc repro'

pipeline: .env ## run Lab 03 end-to-end (after up/bootstrap/seed/ingest)
	@$(MAKE) --no-print-directory split
	@$(MAKE) --no-print-directory train
	@$(MAKE) --no-print-directory evaluate
	@$(MAKE) --no-print-directory dvc-add
	@$(MAKE) --no-print-directory dvc-push
	@$(MAKE) --no-print-directory register

model-pull: .env ## pull/verify promoted model (registry + DVC/S3)
	$(COMPOSE) run --rm $(APP) python scripts/pull_model.py

serve: .env ## run inference API (foreground)
	$(COMPOSE) run --rm --service-ports $(APP) python scripts/serve.py

batch-score: .env ## score a batch of curated frames
	$(COMPOSE) run --rm $(APP) python scripts/batch_score.py

benchmark: .env ## benchmark inference latency/throughput
	$(COMPOSE) run --rm $(APP) python scripts/benchmark.py

verify: .env ## acceptance checks; exit 0 on success
	$(COMPOSE) run --rm $(APP) python scripts/verify.py

test: .env ## unit tests (mocked, no live services required)
	$(COMPOSE) run --rm $(APP) python -m pytest

lint: .env ## static checks
	$(COMPOSE) run --rm $(APP) python -m ruff check src scripts tests

fmt: .env ## format
	$(COMPOSE) run --rm $(APP) python -m ruff format src scripts tests

clean: ## remove local caches and generated artifacts
	rm -rf .pytest_cache .ruff_cache .venv mlruns models data/datasets data/yolo runs evidence/*.json
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +
	@echo "cleaned"
