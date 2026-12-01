# ADR 0002: Lab 02 Data Ingestion and Dataset Factory

- **Status**: Accepted (reference scaffold)
- **Date**: 2026-11-29
- **Deciders**: WatchTower course team

## Context

Lab 02 needs a reproducible data pipeline that turns raw camera clip metadata into curated, labeled, versioned dataset artifacts. The pipeline must keep Lab 01 contracts stable, run locally with Floci, and produce a manifest that Lab 03 can consume.

## Decision

Use a **hybrid RTSP adapter + same curated contract**:

1. **Synthetic default (`WT_SOURCE_MODE=synthetic`)**: deterministic seed clips, no ffmpeg/camera required. This remains the CI/grading path.
2. **RTSP hybrid (`WT_SOURCE_MODE=rtsp`)**: `make capture` uses `ffmpeg` to pull short clips from Raspberry Pi RTSP sources, writes clip metadata JSON to `wt-raw/clips/...`, and preserves local MP4 segments in `WT_RTSP_OUTPUT_DIR`.
3. **Shared downstream pipeline**: `make ingest` reads raw clip metadata from `wt-raw` regardless of source, samples deterministic curated frames/labels, builds manifest, and writes quality report.
4. **Manifest/provenance**: manifest records `source` (`synthetic`, `rtsp`, or `mixed`) and provenance; dataset card records license/source details for real footage.
5. **Verify**: Lab 01 + Lab 02 checks in `make verify`; synthetic mode expects deterministic seed counts, RTSP mode requires at least one captured clip.

## Options considered

| Option | Pros | Cons | Decision |
|---|---|---|---|
| Synthetic only | Reproducible, no deps | Unrealistic, no camera path | Kept as default |
| RTSP only | Realistic | Flaky, network/hardware dependent, hard to grade | Rejected as sole path |
| **Hybrid RTSP adapter + same contract** | Real camera support, stable downstream contract, deterministic default remains | Requires ffmpeg for RTSP mode, real video decode optional in scaffold | **Chosen** |
| External dataset tool only (DVC/full platform) | Strong versioning ecosystem | Too heavy for Lab 02 initial setup | Deferred; keep manifest contract compatible |

## Consequences

- Students can use real Raspberry Pi RTSP streams without changing Lab 02 contracts.
- `make verify` remains deterministic in synthetic mode.
- RTSP mode requires ffmpeg and reachable camera/network; failures are visible at capture.
- Scaffold sampling still generates deterministic PPM placeholders from metadata; full frame extraction/decoding can be added later behind same keys.
- Provenance becomes more important: RTSP URL, capture time, camera ID, clip duration, and local artifact path are recorded.

## Follow-ups

- Add real frame extraction from captured MP4 clips (ffmpeg/OpenCV) behind same curated keys.
- Add train/val/test split and class-balance reporting.
- Add data drift/statistical quality checks.
- Add quarantine path for invalid records.
- Add motion/event-triggered capture and on-device Pi filtering.