# WatchTower — requirements (Lab 01 worked example)

> This is a worked example of the expected depth, not a template to copy. Replace the numbers
> with ones you can defend, and delete anything you cannot measure.

**Status:** accepted for Lab 01 · **Owner:** platform team · **Last reviewed:** 2026-03-02

## 1. The decision this system supports

WatchTower turns 40 CCTV feeds across three sites into person and vehicle events that an operator
can act on within one minute. The system exists so that a small security team can cover more
cameras without watching more screens.

The system is wrong in two directions, and they do not cost the same:

- **Missed event** — nobody is alerted while something is happening. Cost is the incident itself.
- **Nuisance alert** — an operator is interrupted for nothing. Cost is attention and trust.

The design is recall-first on after-hours person events, with a hard cap on alert volume per
camera-hour to protect operator trust.

## 2. Users and jobs

| User | Job to be done | Needs from WatchTower |
| --- | --- | --- |
| Operator | Respond to live alerts | One alert with camera, time, label, confidence, clip link; ≤ 60 s old |
| Site manager | Review the week | Events per site, false-alert rate, camera uptime |
| Auditor | Answer "why was this alert raised?" | Event record, model version, threshold, source clip, immutable log |
| Platform engineer | Keep it running | Health per camera, queue depth, drift and cost signals, a runbook |
| Data protection officer | Bound the privacy risk | Retention per data class, masking evidence, access log, deletion path |

## 3. Service level indicators and objectives

| SLI | Definition | SLO | Measured at |
| --- | --- | --- | --- |
| Ingest freshness | `ingested_at - captured_at` | p95 ≤ 30 s | ingest worker, per clip |
| Alert latency | `alert_sent_at - captured_at` | p95 ≤ 60 s | event service, per event |
| Detection recall | TP / (TP + FN), person, after hours | ≥ 0.85 | weekly labelled sample (Lab 03/06) |
| Detection precision | TP / (TP + FP), person, after hours | ≥ 0.80 | weekly labelled sample |
| Alert volume | alerts per camera-hour | ≤ 6 | event store, hourly |
| Availability | successful health probes / total | ≥ 99.5% monthly | probe, 1/min |
| Unit cost | total run cost / camera-month | ≤ $12 (target) | cost report, monthly |
| Traceability | events with model version + threshold | 100% | event schema check, daily |

Error budget at 99.5%: 0.5% of 43,200 minutes ≈ **216 minutes per month**.

## 4. Error costs and the operating point

Planning assumptions, to be replaced with incident data after Lab 06:

| Outcome | Assumption | Cost |
| --- | --- | --- |
| Missed after-hours intrusion | 1 in 20 becomes a real loss of $100,000 | ≈ $5,000 expected |
| Nuisance alert | 4 operator minutes at $0.75/min, plus fatigue | ≈ $3 |

The ratio is roughly **1,600:1**, so the threshold is chosen for recall and then capped by alert
volume. If precision falls below 0.80, the team reduces sensitivity on *low-risk* zones first
(car park during business hours) rather than globally, because a global change trades away the
highest-cost misses.

Two consequences follow and must be visible in the design:

1. Thresholds are per zone and per time window, not one global number.
2. Every threshold change is versioned and appears in the audit record for the events it affects.

## 5. Data classes and retention

| Data class | Examples | Retention | Notes |
| --- | --- | --- | --- |
| Raw video | 30 s event clips, 1 fps baseline | 30 days | encrypted at rest; access logged |
| Curated frames | sampled frames, labels, dataset versions | 12 months | no audio, faces not annotated |
| Events | label, boxes, confidence, model version | 24 months | personal data; export restricted |
| Model artefacts | weights, metrics, dataset manifest | life of model + 12 months | hash + training data version |
| Logs | service logs, audit trail | 90 days prod, 7 days lab | no frame content in logs |

## 6. Privacy and security constraints

- **No audio capture.** Disabled at the camera profile, not just in code.
- **Masking.** Neighbouring property and public pavement are masked at ingest; masked pixels are
  never written to the curated bucket.
- **Purpose limitation.** Footage is used for security events and model evaluation only.
- **Access.** Role-based; every view and export of a clip is written to an append-only audit log.
- **Deletion.** An event and its clips can be deleted by ID; deletion is recorded, and derived
  datasets are rebuilt from a manifest that excludes the deleted record.
- **Auditability.** An event must resolve to: camera, capture time, model version, threshold
  version, and the clip that produced it.

Lab 08 turns these into a privacy impact assessment and a technical control matrix. Lab 01 only
has to make them representable in the schema and retention rules.

## 7. Out of scope for Lab 01

- Model training, tracking or evaluation (Lab 03).
- Alert delivery integrations (email, SMS, webhook) — Lab 04/06.
- Operator UI (Lab 07).
- Real RTSP connectivity, camera onboarding and credentials (Lab 02/08).
- Multi-tenant isolation and billing (Lab 08).
- Production IAM, VPC and encryption keys — the local emulator does not enforce them, and the ADR
  records that gap explicitly.

## 8. Open questions

| Question | Owner | Resolved by |
| --- | --- | --- |
| Is 1 fps baseline enough to reconstruct an incident? | security lead | Lab 02 sampling experiment |
| Which zones may run at higher sensitivity? | site managers | Lab 06 threshold review |
| What is the real cost per camera-month? | platform | Lab 05 cost report |
| How long must derived datasets survive a deletion request? | DPO | Lab 08 assessment |
