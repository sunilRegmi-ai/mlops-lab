SHELL := /bin/bash
PY ?= python3
COMPOSE ?= docker compose
ENDPOINT ?= http://localhost:4566

# Make every variable in .env available to recipes.
-include .env
export
export PYTHONPATH := src

.DEFAULT_GOAL := help

.PHONY: help up wait down bootstrap seed capture ingest validate warehouse manifest verify test lint fmt clean

help: ## show this help
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_.-]+:.*?## / {printf "  \033[1m%-12s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

.env:
	@cp .env.example .env
	@echo "created .env from .env.example"

up: .env ## start the local cloud and wait for it
	$(COMPOSE) up -d
	@$(MAKE) --no-print-directory wait

wait: ## block until the emulator answers S3 calls
	@printf "waiting for %s " "$${AWS_ENDPOINT_URL:-$(ENDPOINT)}"
	@for _ in $$(seq 1 30); do \
		if aws --endpoint-url "$${AWS_ENDPOINT_URL:-$(ENDPOINT)}" s3 ls >/dev/null 2>&1; then \
			echo "ready"; exit 0; \
		fi; \
		printf "."; sleep 2; \
	done; \
	echo " timed out (is the container running? check 'docker compose ps')"; exit 1

down: ## remove resources, then stop the emulator
	@bash infra/teardown.sh || true
	@$(COMPOSE) down -v
	@echo "stack down"

bootstrap: .env ## create resources (idempotent)
	@bash infra/bootstrap.sh

seed: .env ## deterministic camera and clip data
	@$(PY) scripts/seed_cameras.py

capture: .env ## capture RTSP clips/metadata into wt-raw (hybrid mode)
	@$(PY) scripts/capture_rtsp.py

ingest: .env ## ingest/sample raw clips into curated frames/labels/manifest
	@$(PY) scripts/ingest_frames.py

validate: .env ## run dataset quality checks and write quality report
	@$(PY) scripts/validate_dataset.py --output evidence/quality-report.json

warehouse: .env ## ELT curated data into DuckDB and write analytical report
	@$(PY) scripts/build_warehouse.py --report evidence/warehouse-report.json

manifest: .env ## rebuild dataset manifest from curated objects
	@$(PY) scripts/build_dataset_manifest.py

verify: .env ## acceptance checks; exit 0 on success
	@$(PY) scripts/verify.py

test: ## unit tests against mocked AWS
	@$(PY) -m pytest

lint: ## static checks
	@$(PY) -m ruff check src scripts tests

fmt: ## format
	@$(PY) -m ruff format src scripts tests

clean: ## remove local caches (not the emulator)
	@rm -rf .pytest_cache .ruff_cache .venv *.egg-info
	@find . -name '__pycache__' -type d -prune -exec rm -rf {} +
	@echo "cleaned"
