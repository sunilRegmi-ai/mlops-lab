# WatchTower Course Architecture & Lab 01 Step-by-Step Guide

This guide prepares you for **Lab 01** and explains how the full **WatchTower** project evolves across all 8 chapters/labs. It is grounded in the current repository materials:

- `README.md` — course and lab map
- `README.md` — lab series design
- `lab-01.md` — Lab 01 handout
- `lab-01/reference/watchtower/` — Lab 01 reference implementation
- `labs.html` — project lab deck

> **Local-only workflow:** this guide assumes you work locally. Do **not** push changes until you are ready.

---

## 1. Course Goal and Project Spine

The course builds one running system, **WatchTower**, instead of eight disconnected exercises.

**Scenario:** a facilities company operates 40 cameras across 3 sites. It wants automated person/vehicle event detection with a 60-second alert budget, privacy controls, and auditable decisions.

**Invariant lab contract:**

```bash
make up        # start local cloud/services
make bootstrap # create resources (idempotent)
make seed      # deterministic realistic data
make verify    # machine-checkable acceptance
make down      # tear everything down
```

**Definition of done:** a clean clone reaches a green `make verify` with no manual steps.

---

## 2. Tools & Frameworks Across the Course

| Layer | Tool / Framework | Used in | Purpose | Status |
|---|---|---|---|---|
| Container runtime | Docker Engine + Docker Compose v2 | Lab 01+ | Run emulator and later services reproducibly | Required now |
| Local AWS emulator | Floci (`floci/floci:latest`) | Lab 01+ | LocalStack-compatible AWS API on `http://localhost:4566` | Required now |
| Cloud interface | AWS CLI v2 / boto3 | Lab 01+ | Same S3/SQS/DynamoDB/Logs API style as production | Required now |
| Language/runtime | Python 3.11+ | Lab 01+ | Adapters, seed/verify scripts, tests, later ML/services | Required now |
| Task interface | GNU Make | Lab 01+ | Stable command contract for humans and CI | Required now |
| Testing | pytest, moto | Lab 01+ | Unit tests with mocked AWS; no network dependency | Required now |
| Lint/format | Ruff | Lab 01+ | Static checks and formatting | Required now |
| Version control | Git | Lab 01+ | Track code, docs, ADRs, evidence | Required now |
| Data/versioning | DVC/object manifests *(planned)* | Lab 02+ | Dataset/version provenance and reproducibility | Planned |
| Experiment tracking | MLflow | Lab 03+ | Track experiments, metrics, model artifacts/registry | Planned |
| Model | YOLOv8n (or equivalent lightweight detector) | Lab 03+ | Person/vehicle detection; CPU-friendly inference later | Planned |
| Serving/API | FastAPI/Uvicorn or lightweight HTTP service *(planned)* | Lab 04+ | Real-time inference endpoint / batch scorer | Planned |
| CI/CD/CT | GitHub Actions or equivalent CI runner *(planned)* | Lab 05+ | Lint/test/build/retrain/promotion gates | Planned |
| Observability | Prometheus + Grafana | Lab 06+ | Metrics, dashboards, alerts, SLO monitoring | Planned |
| LLM app layer | LLM API + eval harness *(planned)* | Lab 07+ | Incident summarizer / NL event query with guardrails | Planned |
| Scale/governance | Load testing + privacy/audit controls *(planned)* | Lab 08+ | Multi-camera scale-out, PIA, audit trail | Planned |

**Hardware profile:**
- Labs 01, 02, 04–08: laptop-class CPU is sufficient.
- Lab 03: one T4-class GPU (or cloud notebook) recommended for detector fine-tuning; later labs can consume precomputed detections.

---

## 3. Overall WatchTower Architecture (End-State)

The end-state system has two main paths plus a control plane. Each lab adds behavior to this same map rather than creating a new project.

```text
                        ┌──────────────────────────────────────────────────────────────┐
                        │                         CONTROL PLANE                        │
                        │  CI/CD/CT · monitoring · audit · privacy · cost · runbooks  │
                        │           Lab 05 · Lab 06 · Lab 07 · Lab 08                │
                        └──────────────────────────────────────────────────────────────┘

ONLINE / REAL-TIME PATH
Camera feeds -> Ingest/Sampling -> Raw Store (S3) -> Detector/Inference -> Event Queue -> Alerting/Operator UI
   (L01)            (L02)             (L01)             (L03/L04)           (L01)         (L06/L07)

OFFLINE / LEARNING PATH
Frames/Labels -> Dataset Version -> Training/Eval -> Model Registry -> Promotion/Deploy -> Monitoring/Retraining
    (L02)            (L02)             (L03)            (L05/MLflow)       (L05)              (L06)

CROSS-CUTTING
Requirements/ADR · Privacy/Retention · Audit trail · SLOs · Incident response · Governance
(L01)              (L01/L08)          (L07/L08)      (L01+)   (L06)              (L08)
```

### 3.1 End-State Components

| Component | Responsibility | Primary tech | Introduced |
|---|---|---|---|
| Camera registry | Camera metadata, site, status, retention policy | DynamoDB `wt-cameras` | Lab 01 |
| Raw footage store | Source of truth for clips/frames | S3 `wt-raw` | Lab 01 |
| Curated store | Sampled frames, labels, datasets, eval slices | S3 `wt-curated` | Lab 01/02 |
| Model store/registry | Model artifacts and promotion metadata | S3 `wt-models`, MLflow | Lab 01/03/05 |
| Work queue | Decouple ingestion from processing; retries | SQS `wt-frame-jobs` + DLQ | Lab 01 |
| Event catalogue | Detection/alert records, queryable by camera/time | DynamoDB `wt-events` + GSI | Lab 01/04 |
| Ingestion/sampling | Pull/receive clips, sample frames, attach metadata | Python workers/scripts | Lab 02 |
| Dataset factory | Labels, quality checks, versioned dataset manifests | Python + validation/DVC-style manifests | Lab 02 |
| Training pipeline | Fine-tune/evaluate detector, track experiments | YOLOv8n + MLflow | Lab 03 |
| Serving layer | Batch scoring and real-time inference API | Python service + container | Lab 04 |
| Automation | CI/CD/CT, tests, build, retrain, promotion | CI + Make targets | Lab 05 |
| Monitoring | Drift, alert quality, latency, DLQ depth, dashboards | Prometheus/Grafana/logs | Lab 06 |
| LLM assistant | Incident summaries, NL query over events | LLM + eval/cost guardrails | Lab 07 |
| Governance | Privacy masking, audit, load/scale, PIA | Policies + tests + docs | Lab 08 |

### 3.2 Architecture Principles

1. **Configuration over rewrite.** Emulator endpoint is config (`AWS_ENDPOINT_URL`), not architecture.
2. **Source of truth in object storage.** Raw data lands in S3; derived artifacts are traceable.
3. **Idempotent infrastructure.** `bootstrap` can run twice safely.
4. **Thin adapters.** AWS SDK calls live in small modules; business logic stays testable.
5. **Evidence as code.** `verify.py` and tests produce machine-checkable outcomes.
6. **Design for failure.** DLQ, retries, auditability, and explicit error costs are first-class.
7. **Incremental evolution.** Later labs extend interfaces; they should not rename core resources casually.

---

## 4. Lab-to-Subarchitecture Map

Use this map when designing later chapters/labs so they plug into the same system.

| Lab | Chapter | Subarchitecture added | Key interfaces/artifacts | Depends on |
|---|---|---|---|---|
| 01 | AI system architecture | Local cloud platform + system framing | `compose.yaml`, `infra/bootstrap.sh`, adapters, `docs/requirements.md`, ADR | none |
| 02 | Data engineering | Ingestion, sampling, labeling, dataset versioning | raw/curated buckets, dataset manifests, quality reports | Lab 01 stores/queues |
| 03 | Model development | Training/evaluation/experiment tracking | MLflow runs, model artifact, slice metrics | Lab 02 datasets |
| 04 | Deployment/serving | Batch scorer + real-time inference | service container/API, latency benchmark, event writes | Lab 01 catalog/queue, Lab 03 model |
| 05 | MLOps automation | CI/CD/CT pipeline and promotion | pipeline config, automated tests, registry promotion | Labs 01–04 |
| 06 | Monitoring/maintenance | Observability, drift, alert quality, runbooks | dashboards, alerts, postmortem, retraining trigger | Labs 04–05 |
| 07 | LLMOps/agentic | Incident summarizer/NL query assistant | prompt/model eval, cost/latency guardrails, tool use | Lab 06 events/ops data |
| 08 | Scale/responsible AI | Multi-camera scale, privacy, audit, governance | load test, PIA, audit trail, retention/masking controls | all prior labs |

---

## 5. Lab 01 Make-Ready Checklist

### 5.1 Required Tools

Install/check these before starting:

```bash
docker --version
docker compose version
aws --version
python3 --version
make --version
git --version
```

**Expected:** Docker 24+, Compose v2, AWS CLI v2, Python 3.11+, GNU Make, Git.

### 5.2 Disk/Environment

- ~8 GB free for emulator image + Python env (Lab 02 adds ~5 GB for data).
- Port `4566` free.
- No real AWS credentials required; emulator uses dummy `test/test`.

### 5.3 Local Safety Check

Before creating resources, confirm you are targeting the emulator:

```bash
export AWS_ENDPOINT_URL=http://localhost:4566
export AWS_DEFAULT_REGION=us-east-1
export AWS_ACCESS_KEY_ID=test
export AWS_SECRET_ACCESS_KEY=test
aws s3 ls
aws sts get-caller-identity
```

`aws s3 ls` should return quickly (empty is fine). If it hits real AWS or hangs, fix endpoint/config first.

---

## 6. Step-by-Step: Achieve Lab 01

You can either **build from scratch** (learning path) or **run the reference implementation** (validation path). Do both if possible: run reference first, then reproduce it yourself.

### Path A — Run the Reference Implementation Locally (fast validation)

From repo root:

```bash
cd lab-01/reference/watchtower
cp .env.example .env
make up
make bootstrap
make seed
make verify
make test
```

Expected verification shape:

```text
[ok] buckets  wt-raw wt-curated wt-models
[ok] tables   wt-cameras wt-events (+ camera-time gsi)
[ok] queue    wt-frame-jobs (+ dlq, maxReceiveCount 5)
[ok] logs     /watchtower/lab1
[ok] s3       round-trip 22 bytes
[ok] sqs      round-trip 1 message
[ok] seed     3 cameras, 5 clips
PASS lab-01
```

Tear down when done:

```bash
make down
```

Capture evidence:

```bash
mkdir -p evidence
make verify | tee evidence/verify.txt
echo "exit:${PIPESTATUS[0]}"
```

### Path B — Build Lab 01 from Scratch (student path)

#### Step 1: Create workspace

```bash
mkdir -p watchtower && cd watchtower
git init
mkdir -p infra src/watchtower scripts tests docs/adr evidence
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

Create `.gitignore` before first commit:

```gitignore
.env
.venv/
__pycache__/
.pytest_cache/
.ruff_cache/
*.egg-info/
data/
evidence/
```

#### Step 2: Define dependencies

Create `pyproject.toml` with:
- runtime: `boto3`
- dev: `pytest`, `moto[s3,sqs,dynamodb]`, `ruff`
- package source: `src/`

Install:

```bash
python -m pip install -e ".[dev]"
```

#### Step 3: Add local cloud config

Create `.env.example` and `.env`:

```env
AWS_ENDPOINT_URL=http://localhost:4566
AWS_DEFAULT_REGION=us-east-1
AWS_ACCESS_KEY_ID=test
AWS_SECRET_ACCESS_KEY=test

WT_RAW_BUCKET=wt-raw
WT_CURATED_BUCKET=wt-curated
WT_MODELS_BUCKET=wt-models
WT_CAMERAS_TABLE=wt-cameras
WT_EVENTS_TABLE=wt-events
WT_FRAME_QUEUE=wt-frame-jobs
WT_FRAME_DLQ=wt-frame-dlq
WT_LOG_GROUP=/watchtower/lab1
WT_SKIP_LOGS=0
```

Create `compose.yaml` with Floci on `4566:4566` (optional Docker socket mount for console).

Start emulator:

```bash
docker compose up -d
aws --endpoint-url http://localhost:4566 s3 ls
```

#### Step 4: Implement idempotent infrastructure

Create `infra/bootstrap.sh` that creates only-missing resources:

| Resource | Name | Notes |
|---|---|---|
| S3 bucket | `wt-raw` | source of truth for ingested footage |
| S3 bucket | `wt-curated` | sampled frames/labels/datasets |
| S3 bucket | `wt-models` | model artifacts |
| DynamoDB table | `wt-cameras` | PK `camera_id` (S) |
| DynamoDB table | `wt-events` | PK `event_id` (S), GSI `camera_id-captured_at-index` |
| SQS queue | `wt-frame-dlq` | dead-letter queue |
| SQS queue | `wt-frame-jobs` | redrive to DLQ, `maxReceiveCount=5` |
| CloudWatch Logs group | `/watchtower/lab1` | 7-day retention; allow `WT_SKIP_LOGS=1` fallback |

Create `infra/teardown.sh` as the exact reverse; safe when resources are absent.

**Rules:**
- Idempotent: second run prints existing/no-op and exits 0.
- Non-interactive.
- Fail loudly with actionable errors.
- Read names/config from `.env`.

#### Step 5: Write thin adapters

Implement in `src/watchtower/`:

- `config.py` — only module reading env; immutable settings object.
- `storage.py` — S3 ensure/put/get/list; bytes in/out.
- `events.py` — SQS ensure/send/receive/delete/depth; DLQ wiring.
- `catalog.py` — DynamoDB ensure/camera CRUD/event CRUD/counts.

Design constraints:
- Accept optional injected client for tests.
- No env reads outside `config.py`.
- Errors include resource, operation, next step.

#### Step 6: Seed deterministic data

Create `scripts/seed_cameras.py`:
- exactly **3 cameras** in `wt-cameras`
- exactly **5 clip records** in `s3://wt-raw/clips/<camera_id>/<clip_id>.json`
- fixed IDs/timestamps; ISO-8601 UTC with explicit offset
- safe to rerun

#### Step 7: Verification script

Create `scripts/verify.py` that exits `0` on pass, `1` on fail. It should check:

1. buckets exist
2. tables exist; `wt-events` has camera/time GSI
3. queue has DLQ redrive with `maxReceiveCount=5`
4. log group exists or documented skip
5. S3 round-trip byte-exact; probe deleted
6. SQS send/receive/delete; depth returns to 0
7. seed counts/timestamps preserved

#### Step 8: Makefile contract

Expose this interface:

```make
make up
make bootstrap
make seed
make verify
make down
make test
make lint
```

All targets should work from a clean clone with no manual arguments.

#### Step 9: Tests

Add adapter unit tests under `tests/` using `moto` (no real network/container required). Cover happy path and key failure behavior.

#### Step 10: Docs and evidence

Write:
- `docs/requirements.md` — decision, users, SLIs/SLOs, error costs, retention/privacy, out-of-scope.
- `docs/adr/0001-system-architecture.md` — context, decision, options/trade-offs, consequences, follow-ups.
- `docs/reflection.md` — max 300 words: what broke, how detected, control added.
- `evidence/verify.txt` — real `make verify` output.

#### Step 11: Final acceptance run

```bash
make down
make up
make bootstrap
make bootstrap   # second run must be no-op
make seed
make verify
make test
make lint
```

---

## 7. Run the Course Site Locally

From repo root:

```bash
python3 -m http.server 8000
```

Open:

- `http://localhost:8000/index.html` — course hub
- `http://localhost:8000/labs.html` — labs deck
- `http://localhost:8000/chapter-01-ai-system-architecture.html` — chapter deck

PDF export: open a deck with `?print-pdf`, then print landscape with no margins.

---

## 8. Troubleshooting Lab 01

| Symptom | Likely cause | Fix |
|---|---|---|
| `aws s3 ls` hangs | `AWS_ENDPOINT_URL` not set | Export endpoint or load `.env` |
| `Connection refused` on 4566 | Emulator not running | `docker compose up -d`, then wait/check `docker compose ps` |
| Port 4566 already allocated | Another emulator/container | `docker ps`; stop conflicting container |
| `BucketAlreadyOwnedByYou` / create errors on rerun | Bootstrap not idempotent | Check existence before create (`head-bucket`, describe/get) |
| CLI hits real AWS | Missing endpoint/creds | Verify env vars; use `test/test`; never commit real creds |
| Console blank | Docker socket not mounted | Optional; use CLI as source of truth |
| CloudWatch Logs calls fail | Emulator lacks Logs | Set `WT_SKIP_LOGS=1` and document substitution |
| Verify passes only once | Leftover state | `make down` (remove volumes), rerun full loop |
| Tests require Docker | Tests hit emulator/network | Use `moto` and injected clients in unit tests |

---

## 9. What to Keep Stable for Later Labs

To avoid breaking the WatchTower spine, keep these stable unless you record an ADR:

- Make target names: `up/bootstrap/seed/verify/down/test/lint`
- Core resource names: `wt-raw`, `wt-curated`, `wt-models`, `wt-cameras`, `wt-events`, `wt-frame-jobs`, `wt-frame-dlq`
- Endpoint/config pattern: single settings/config source
- Evidence pattern: `verify.py` exit code is authoritative
- Docs pattern: requirements + ADRs + reflections accumulate in `docs/`

---

## 10. Suggested Next Artifacts (Optional, Local)

After Lab 01 is green, create placeholders for future subarchitectures:

```text
docs/
  adr/
  architecture/
    00-overall-watchtower.md
    01-platform.md          # Lab 01
    02-data-pipeline.md     # Lab 02
    03-model-dev.md         # Lab 03
    04-serving.md           # Lab 04
    05-automation.md        # Lab 05
    06-monitoring.md        # Lab 06
    07-llmops.md            # Lab 07
    08-scale-governance.md  # Lab 08
```

This keeps the overall architecture stable while allowing each chapter/lab to own its subarchitecture.