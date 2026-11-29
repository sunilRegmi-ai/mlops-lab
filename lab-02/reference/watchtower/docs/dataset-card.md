# WatchTower Dataset Card — Lab 02 (v1 scaffold)

## Summary

- **Name**: WatchTower Lab 02 curated dataset scaffold
- **Version**: `v1` (configurable via `WT_DATASET_VERSION`)
- **Source**: Deterministic synthetic generation from Lab 01 seeded clip metadata
- **Purpose**: Validate data pipeline contracts before full real-data ingestion and model training

## Composition

- **Raw inputs**: 3 cameras, 5 clip metadata records in `wt-raw/clips/...`
- **Curated frames**: deterministic PPM placeholders, `WT_SAMPLE_FRAMES_PER_CLIP` per clip (default 3)
- **Labels**: JSON per frame with class in `person,vehicle` (configurable), bbox placeholder
- **Manifest**: `datasets/v1/manifest.json` with counts, classes, provenance

## Schema

### Label record

```json
{
  "frame_key": "frames/cam-lb-01/clip-0001_frame_001.ppm",
  "camera_id": "cam-lb-01",
  "clip_id": "clip-0001",
  "frame_index": 1,
  "captured_at": "2026-03-02T07:14:00+00:00",
  "labels": [{"class": "person", "bbox": [0,0,1,1]}],
  "label_source": "synthetic",
  "label_schema_version": 1
}
```

## Provenance & licensing

- **Generator**: `scripts/ingest_frames.py` / `watchtower.sampling`
- **Deterministic**: yes, for same seed/settings
- **License**: synthetic/generated; no external footage redistributed in this scaffold
- **When using real/public data**: record source URL, license/terms, download date, subset rule, and transforms in this card and manifest.

## Quality checks

`make validate` / `verify.py` checks:

- Manifest presence and required fields
- Frame/label object counts match manifest
- Label JSON schema fields present
- `captured_at` ISO-8601 UTC
- Label classes in allowed set
- Frame/label basename parity

## Known limitations / biases

- Placeholder frames are not realistic surveillance imagery.
- Labels are deterministic placeholders, not human-verified.
- No day/night/weather distribution realism.
- No train/val/test split in initial scaffold (add in full Lab 02).

## Intended use

- Lab 02 pipeline setup, contract testing, CI-friendly verification.
- Lab 03 should only consume once manifest/quality/provenance meet training criteria.