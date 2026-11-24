# Lab 05 Subarchitecture — MLOps Automation (Planned)

## Status

- **Lab:** 05 — MLOps and Automation
- **State:** planned
- **Depends on:** Labs 01–04

## Goal

Automate test/build/deploy/retrain/promotion workflows with quality gates.

## Planned Components

| Component | Planned tech | Output |
|---|---|---|
| CI | GitHub Actions/equivalent | lint/test/verify pipeline |
| CD | container build/publish/deploy | deployable service image |
| CT | scheduled/triggered retraining | candidate model run |
| Promotion gate | MLflow/registry + checks | promoted model version |

## Interfaces

- **Input:** code, tests, datasets, model runs.
- **Output:** green pipeline, registered/promoted candidate.
- **Downstream:** Lab 06 monitors promoted model; Lab 08 audits changes.

## Acceptance Evidence (target)

- Green pipeline + auto-registered candidate; reproducible CI run.