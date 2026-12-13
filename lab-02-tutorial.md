# Lab 02 Tutorial — Data Ingestion and Dataset Factory (Initial Setup)

**WatchTower · Chapter 2 · Data Engineering for ML Systems**

This tutorial walks you through Lab 02 setup and the **hybrid RTSP ingestion path**. Lab 02 builds on the Lab 01 platform: you ingest camera clips/frames (synthetic seed or real Raspberry Pi RTSP), sample and label data, validate quality, and publish a versioned dataset with provenance.

> **Recommended path:** Use a **hybrid RTSP adapter + same curated contract**. Capture short clips from a Raspberry Pi RTSP stream into `wt-raw`, then run the same Lab 02 sampling, manifest, quality, and verification pipeline. Keep `WT_SOURCE_MODE=synthetic` as the deterministic default for CI/grading.

---

## 1. Learning outcomes

By the end of Lab 02 setup, you should be able to:

1. Extend the Lab 01 WatchTower repo without breaking the existing `make up/bootstrap/seed/verify/down` contract.
2. Define the data path from raw footage to curated, versioned dataset artifacts.
3. Create deterministic ingestion/sampling metadata and dataset manifests.
4. Add data quality checks and provenance records.
5. Produce machine-checkable evidence for a versioned dataset and quality report.

---

## 2. Prerequisites

### Required

- **Lab 01 complete**: `make verify` passes from a clean clone.
- Docker Engine + Compose v2, AWS CLI v2, Python 3.11+, Make, Git.
- ~8 GB for emulator/images + ~5 GB for clips/datasets (if using real/public clips).

### Recommended

- `ffmpeg` (required for RTSP capture path; optional for synthetic default).
- `opencv-python` or `Pillow` (if doing image sampling/inspection).
- `jq` for quick JSON inspection.
- A Raspberry Pi camera publishing RTSP, e.g. `rtsp://<pi-ip>:8554/cam` (MediaMTX/libcamera-rtsp stack), reachable from your lab host.

### Verify baseline

From your Lab 01 `watchtower/` repo:

```bash
make up
make bootstrap
make seed
make verify
```

Expected: `PASS lab-01`.

---

## 3. Lab 02 target contract

Keep the Lab 01 interface stable and extend it:

```bash
make up          # start local cloud
make bootstrap   # create Lab 01 + Lab 02 resources (idempotent)
make seed        # seed cameras; synthetic clips in default mode
make capture     # RTSP mode only: capture clips/metadata into wt-raw
make ingest      # sample raw clips into curated frames/labels/manifest
make validate    # run data quality checks
make warehouse   # ELT curated facts into DuckDB; run SQL checks
make verify      # Lab 01 checks + Lab 02 dataset/provenance checks
make down        # tear down resources and emulator
```

> If you prefer, `make seed` can call ingestion/sampling, but keep targets explicit and documented. `make verify` must remain the final machine-checkable gate.

---

## 4. Architecture recap

From `lab/docs/architecture/02-data-pipeline.md`:

| Component | Planned role | Output |
|---|---|---|
| Ingestion worker | Read jobs/camera metadata, land clip/frame objects | Objects in `wt-raw` |
| Sampling | Extract/select frames | Sampled frames in `wt-curated` |
| Labeling workflow | Create/validate labels | Labeled dataset records |
| Data validation | Schema/stats/quality checks | Quality report, quarantine/fail signals |
| Analytical warehouse | Load curated facts, transform with SQL | DuckDB file + analytical report |
| Dataset versioning | Manifest + provenance + license | Versioned dataset in `wt-curated` |

### Interfaces

- **Inputs**: `wt-frame-jobs` (SQS), camera metadata in `wt-cameras` (DynamoDB), raw clips in `wt-raw`.
- **Outputs**: curated frames/manifests in `wt-curated`, quality/provenance/evidence in `docs/` or `evidence/`.
- **Downstream**: Lab 03 training consumes versioned dataset manifests.

---

## 5. Initial repo setup

Start from your Lab 01 repo. Create a branch or checkpoint:

```bash
git status
git checkout -b lab-02-data-pipeline
```

### Suggested folder additions

```text
watchtower/
  infra/
    bootstrap.sh          # extend with Lab 02 resources if needed
    teardown.sh
  src/watchtower/
    config.py
    storage.py
    events.py
    catalog.py
    ingestion.py          # new: raw ingestion helpers
    sampling.py           # new: frame sampling helpers
    validation.py         # new: quality checks
    dataset.py            # new: manifest/version/provenance
  scripts/
    seed_cameras.py
    ingest_frames.py      # new
    sample_frames.py      # new (or combined with ingest)
    validate_dataset.py   # new
    build_dataset_manifest.py  # new
    verify.py             # extend
  data/
    raw/                  # local temp/downloads (gitignored)
    curated/              # local temp outputs (gitignored)
    labels/               # small label files if used (be careful with licensing)
  docs/
    requirements.md
    adr/
      0001-system-architecture.md
      0002-data-pipeline.md   # new
    dataset-card.md           # new
    reflection.md
  evidence/
    verify.txt
    quality-report.json       # new
    dataset-manifest.json     # new
  tests/
    test_storage.py
    test_events.py
    test_catalog.py
    test_validation.py        # new
    test_dataset.py           # new
```

> Keep `.gitignore` strict: `.env`, `.venv/`, `__pycache__/`, `data/`, local clips, generated artifacts, and any restricted datasets.

---

## 6. Environment and configuration

Extend `.env.example` and `Settings` carefully. Do not break Lab 01 keys.

### Suggested additions

```env
# Lab 02
WT_DATASET_VERSION=v1
WT_CURATED_PREFIX=datasets/
WT_SAMPLE_FRAMES_PER_CLIP=3
WT_LABEL_SCHEMA_VERSION=1
WT_ALLOWED_LABELS=person,vehicle

# Hybrid RTSP ingestion (optional)
WT_SOURCE_MODE=synthetic          # synthetic|rtsp
WT_RTSP_SOURCES=cam-lb-01=rtsp://pi-lb.local:8554/cam;cam-ent-01=rtsp://pi-ent.local:8554/cam
WT_RTSP_TRANSPORT=tcp
WT_RTSP_CLIP_SECONDS=5
WT_FFMPEG_BIN=ffmpeg
WT_RTSP_OUTPUT_DIR=data/raw/rtsp
```

### Config rule

Only `src/watchtower/config.py` should read environment variables. All new modules receive `Settings`.

---

## 7. Data strategy

### Option A — Hybrid RTSP adapter (recommended)

Use a Raspberry Pi camera as a real RTSP source, but keep the downstream dataset contract identical to synthetic mode.

1. **Publish RTSP on Raspberry Pi** (example using MediaMTX/libcamera):
   ```bash
   # On Raspberry Pi (example)
   libcamera-vid -t 0 --inline -o - | ffmpeg -i - -c copy -f rtsp rtsp://0.0.0.0:8554/cam
   ```
2. **Configure WatchTower** in `.env`:
   ```env
   WT_SOURCE_MODE=rtsp
   WT_RTSP_SOURCES=cam-lb-01=rtsp://<pi-ip>:8554/cam
   WT_RTSP_TRANSPORT=tcp
   WT_RTSP_CLIP_SECONDS=5
   ```
3. **Capture raw clips/metadata**:
   ```bash
   make capture
   ```
   This writes clip metadata JSON to `s3://wt-raw/clips/<camera_id>/<clip_id>.json` and keeps local MP4 segments in `WT_RTSP_OUTPUT_DIR`.
4. **Run the same pipeline**:
   ```bash
   make ingest
   make validate
   make verify
   ```

**Raw RTSP clip metadata contract** (same contract shape, real source):
```json
{
  "clip_id": "cam-lb-01-20260302T071400Z-001",
  "camera_id": "cam-lb-01",
  "captured_at": "2026-03-02T07:14:00+00:00",
  "duration_seconds": 5,
  "encoding": "h264",
  "source": "rtsp",
  "rtsp_url": "rtsp://<pi-ip>:8554/cam",
  "local_path": "data/raw/rtsp/cam-lb-01/cam-lb-01-20260302T071400Z-001.mp4"
}
```

### Option B — Synthetic generator (default for reproducibility/CI)

Generate deterministic clip metadata and curated artifacts. This is the default `make seed` + `make ingest` path and should remain green for grading.

### Option C — Public/approved dataset

Use a small approved dataset subset and record provenance/license in `docs/dataset-card.md` and the manifest.

### Recommended local layout

```text
data/raw/
  rtsp/
    cam-lb-01/cam-lb-01-20260302T071400Z-001.mp4   # local capture (gitignored)
wt-raw (S3)
  clips/cam-lb-01/cam-lb-01-20260302T071400Z-001.json
wt-curated (S3)
  frames/cam-lb-01/cam-lb-01-..._frame_001.ppm
  labels/cam-lb-01/cam-lb-01-..._frame_001.json
  datasets/v1/manifest.json
  datasets/v1/quality-report.json
```

---

## 8. Step-by-step initial setup

### Step 1 — Confirm Lab 01 baseline

```bash
make down
make up
make bootstrap
make seed
make verify
```

Do not start Lab 02 on a broken baseline.

### Step 2 — Extend bootstrap/teardown

Lab 02 primarily reuses Lab 01 resources. You may not need new AWS resources, but you should make bootstrap ensure any Lab 02 prefixes/conventions are documented.

Possible additions:

- SQS queue attributes/tags for ingestion jobs (only if needed)
- S3 object layout conventions under `wt-raw` and `wt-curated`
- Local `evidence/` and `docs/` artifacts

If you add new resources, make them idempotent and include teardown.

### Step 3 — Create an ingestion contract

Define a clip/frame job payload. Example:

```json
{
  "job_id": "job-0001",
  "camera_id": "cam-lb-01",
  "clip_key": "clips/cam-lb-01/clip-001.json",
  "captured_at": "2026-11-23T10:00:00+00:00",
  "site": "loading-bay",
  "source": "synthetic|rtsp"
}
```

Rules:

- timestamps are ISO-8601 UTC with explicit offset
- IDs are deterministic in seed mode; RTSP captures use capture timestamp + camera ID
- payloads are JSON-serializable and versionable
- raw clip metadata includes provenance (`source`, optional `rtsp_url`, `local_path`, `duration_seconds`)

### Step 3b — Capture from Raspberry Pi RTSP (hybrid mode)

If using a real Raspberry Pi camera, set RTSP config and capture before ingestion:

```bash
# .env
WT_SOURCE_MODE=rtsp
WT_RTSP_SOURCES=cam-lb-01=rtsp://<pi-ip>:8554/cam
WT_RTSP_TRANSPORT=tcp
WT_RTSP_CLIP_SECONDS=5

make seed      # seeds camera catalog; skips synthetic clips in rtsp mode
make capture   # ffmpeg captures clip + writes metadata to wt-raw
make ingest
```

**What capture does:**

- Runs `ffmpeg` with `-rtsp_transport tcp -i <url> -t <seconds> -c copy`.
- Saves local MP4 segment to `WT_RTSP_OUTPUT_DIR` (gitignored).
- Writes clip metadata JSON to `s3://wt-raw/clips/<camera>/<clip_id>.json`.
- Preserves the same downstream contract: `make ingest` reads raw clip metadata regardless of source.

### Step 4 — Implement sampling

Start simple. For initial setup, sampling can mean:

- read clip metadata from `wt-raw`
- generate or extract N frames
- write frame records to `wt-curated/frames/...`
- write metadata JSON next to each frame

Keep the sampling deterministic:

```text
frame_id = <camera_id>_<captured_at>_<frame_index>
```

### Step 5 — Add labels

For setup, use a small, explicit label schema:

```json
{
  "frame_key": "frames/cam-lb-01/2026-11-23T10-00-00Z_0001.jpg",
  "camera_id": "cam-lb-01",
  "captured_at": "2026-11-23T10:00:00+00:00",
  "labels": [
    {"class": "person", "bbox": [10, 20, 50, 120]}
  ],
  "label_source": "synthetic",
  "label_schema_version": 1
}
```

If using real labels, record license/source and do not commit restricted data.

### Step 6 — Build a dataset manifest

Write a manifest to `wt-curated`, e.g. `datasets/v1/manifest.json`:

```json
{
  "dataset_version": "v1",
  "created_at": "2026-11-23T22:00:00+00:00",
  "source_bucket": "wt-raw",
  "curated_bucket": "wt-curated",
  "cameras": ["cam-lb-01", "cam-me-01", "cam-cp-01"],
  "num_clips": 5,
  "num_frames": 15,
  "num_labels": 15,
  "label_classes": ["person", "vehicle"],
  "provenance": {
    "generator": "scripts/build_dataset_manifest.py",
    "lab": "lab-02",
    "seed": "deterministic"
  }
}
```

The manifest is the contract Lab 03 will consume.

### Step 7 — Add quality checks

Create `scripts/validate_dataset.py` and/or `src/watchtower/validation.py`. Initial checks:

- manifest exists and is valid JSON
- referenced frame/label keys exist
- timestamps are ISO-8601 UTC
- label classes are from allowed set
- no empty camera_id / missing frame_key
- class counts are reported
- train/val/test split counts sum to total (if split exists)

Output a quality report:

```bash
python scripts/validate_dataset.py --output evidence/quality-report.json
```

### Step 8 — ELT into a local warehouse (DuckDB)

Your curated objects are a **lake**, not a warehouse. Add a small analytical layer so the ETL/ELT distinction is visible in running code:

- **ETL path (already built):** `make ingest` extracts clip metadata, transforms it into frames/labels, and loads curated JSON into `wt-curated`.
- **ELT path (this step):** load the curated label JSON and manifest **first**, then transform with SQL views in DuckDB.

Create `src/watchtower/warehouse.py` and `scripts/build_warehouse.py`. Load one row per label record into `frames`, one row per dataset version into `dataset_manifests`, and expose SQL views:

```sql
-- labels per camera and class
SELECT camera_id, label_class, count(*) AS frames
FROM frames GROUP BY 1, 2 ORDER BY 1, 2;

-- class share (OLAP window)
SELECT label_class, count(*) AS frames,
       round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS pct
FROM frames GROUP BY 1 ORDER BY pct DESC;

-- manifest vs warehouse facts
SELECT * FROM v_manifest_vs_facts;
```

Run it after `make validate`:

```bash
make warehouse
# warehouse: db -> data/warehouse/watchtower.duckdb
# warehouse: frames=15 manifests=1
# warehouse: manifest and warehouse agree
```

`data/` is gitignored, and the warehouse is rebuildable from `wt-curated` at any time: S3 stays the lake of record.

> **Exam link (Chapter 2):** a warehouse is schema-on-write and SQL-first; a lake stores raw/curated objects. This lab keeps the lake and adds a disposable warehouse projection — the standard lakehouse split.

### Step 9 — Extend verify

`make verify` should still pass Lab 01 checks, then Lab 02 checks. Add clear labels:

```text
[ok] lab01    buckets/tables/queues/round-trips/seed
[ok] lab02    curated dataset manifest present
[ok] lab02    quality report passed (0 warnings)
[ok] lab02    warehouse 15 frames, 1 manifest row(s)
PASS lab-02
```

Set `WT_SKIP_WAREHOUSE=1` only when you intentionally run verify without the analytical layer.

### Step 10 — Write docs and evidence

Create/update:

- `docs/adr/0002-data-pipeline.md` — ingestion/sampling/manifest/quality decisions.
- `docs/dataset-card.md` — source, license, splits, fields, known biases, caveats.
- `evidence/quality-report.json` — machine-readable quality output.
- `evidence/dataset-manifest.json` or reference to S3 key.
- `docs/reflection.md` — what broke, how detected, control added.

---

## 9. Suggested Make targets

```make
capture: .env ## capture RTSP clips/metadata into wt-raw (hybrid mode)
	@$(PY) scripts/capture_rtsp.py

ingest: .env ## ingest/sample raw data into curated artifacts
	@$(PY) scripts/ingest_frames.py

validate: .env ## run dataset quality checks
	@$(PY) scripts/validate_dataset.py --output evidence/quality-report.json

warehouse: .env ## ELT curated data into DuckDB and write analytical report
	@$(PY) scripts/build_warehouse.py --report evidence/warehouse-report.json

manifest: .env ## build dataset manifest
	@$(PY) scripts/build_dataset_manifest.py
```

Update `verify` to run Lab 01 + Lab 02 checks, or split as `verify-lab01` and `verify`.

---

## 10. Acceptance checklist (initial Lab 02)

- [ ] Lab 01 still passes: `make verify` or `make verify-lab01`.
- [ ] `make bootstrap` remains idempotent.
- [ ] Raw/curated data layout is documented.
- [ ] Dataset manifest exists and is versioned.
- [ ] Quality report exists and is machine-readable.
- [ ] Warehouse builds: `make warehouse` reports manifest and facts agree.
- [ ] Provenance/license recorded in dataset card.
- [ ] No restricted/raw large data committed to Git.
- [ ] `docs/adr/0002-data-pipeline.md` records trade-offs.
- [ ] Synthetic default passes: `make down && make up && make bootstrap && make seed && make ingest && make validate && make warehouse && make verify`.
- [ ] RTSP hybrid (if used): `WT_SOURCE_MODE=rtsp make seed && make capture && make ingest && make validate && make warehouse && make verify` passes with real camera metadata.

---

## 11. Common pitfalls

| Pitfall | Why it hurts | Fix |
|---|---|---|
| Breaking Lab 01 contract | Later labs/CI depend on it | Keep Make targets and resource names stable |
| Non-deterministic sampling | Verify and debugging become flaky | Fixed IDs, timestamps, seeds, ordering |
| Missing provenance | Dataset cannot be trusted/audited | Record source, license, transforms, version |
| Committing large/raw data | Repo bloat/licensing risk | Gitignore data; store in S3/local temp; commit manifest/card |
| No quality gate | Bad data silently flows to Lab 03 | Add schema/count/class/timestamp checks |
| Parsing images in storage adapter | Breaks thin-adapter design | Keep bytes/keys in storage; parse in ingestion/sampling modules |
| RTSP capture flaky/network-dependent | Lab fails due to camera/network, not data logic | Keep synthetic default for verify; isolate capture as `make capture`; record retries/errors and provenance |
| Committing raw RTSP footage | Privacy/licensing/repo bloat risk | Keep `data/raw/rtsp/` gitignored; store metadata/manifest; document retention/consent in dataset card |

---

## 12. Next step

Once Lab 02 initial setup is green, move to full Lab 02 implementation: real/public subset ingestion, labeling workflow, split creation (train/val/test), drift/quality statistics, and a Lab 03-ready dataset manifest.