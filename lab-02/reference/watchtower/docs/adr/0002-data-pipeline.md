# ADR 0002: Lab 02 Data Ingestion and Dataset Factory

- **Status**: Accepted (reference scaffold)
- **Date**: 2026-11-29
- **Deciders**: WatchTower course team

## Context

Lab 02 needs a reproducible data pipeline that turns raw camera clip metadata into curated, labeled, versioned dataset artifacts. The pipeline must keep Lab 01 contracts stable, run locally with Floci, and produce a manifest that Lab 03 can consume.

## Decision

Use a deterministic synthetic scaffold for initial Lab 02:

1. **Ingest** raw clip metadata from `wt-raw/clips/...`.
2. **Sample** deterministic tiny PPM frames and JSON labels into `wt-curated/frames/...` and `labels/...`.
3. **Build manifest** at `wt-curated/datasets/<version>/manifest.json` with counts, classes, provenance.
4. **Validate** with machine-readable quality report (`evidence/quality-report.json`).
5. **Verify** Lab 01 + Lab 02 checks in `make verify`.

## Options considered

| Option | Pros | Cons | Decision |
|---|---|---|---|
| Synthetic deterministic generator | No ffmpeg/OpenCV, reproducible, CI-friendly, fast | Not realistic video frames | **Chosen for scaffold** |
| Real video subset + ffmpeg/OpenCV | Realistic data path | System deps, licensing/download fragility, harder determinism | Future enhancement behind same manifest contract |
| External dataset tool only (DVC/full platform) | Strong versioning ecosystem | Too heavy for Lab 02 initial setup | Deferred; keep manifest contract compatible |

## Consequences

- Easy clean-clone verification and deterministic tests.
- Manifest/provenance contract is ready for Lab 03.
- Frame content is placeholder; realism/label quality must improve in full Lab 02.
- Quality checks are schema/count/contract focused; statistical/drift checks come later.

## Follow-ups

- Add real/public clip subset ingestion with provenance and license checks.
- Add train/val/test split and class-balance reporting.
- Add data drift/statistical quality checks.
- Add quarantine path for invalid records.
- Integrate DVC or manifest-signing if needed.