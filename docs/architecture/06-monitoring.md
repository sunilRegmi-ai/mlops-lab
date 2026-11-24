# Lab 06 Subarchitecture — Monitoring and Maintenance (Planned)

## Status

- **Lab:** 06 — Monitoring and Maintenance of ML Systems
- **State:** planned
- **Depends on:** Lab 04 serving, Lab 05 automation

## Goal

Observe system/model health, detect drift/failures, and define maintenance/runbook responses.

## Planned Components

| Component | Planned tech | Output |
|---|---|---|
| Metrics collection | Prometheus/instrumentation | latency, errors, queue depth, drift signals |
| Dashboards/alerts | Grafana/alert rules | operational dashboards |
| Drift checks | data/model/performance monitors | drift reports/alerts |
| Runbooks | docs + incident process | postmortem and response playbook |

## Interfaces

- **Input:** service metrics, events, DLQ depth, prediction outcomes.
- **Output:** dashboard, alerts, postmortem, retraining triggers.
- **Downstream:** Lab 07 LLM assistant uses incident/event context; Lab 08 audits controls.

## Acceptance Evidence (target)

- Dashboard + one postmortem; alerts tied to actionable runbooks.