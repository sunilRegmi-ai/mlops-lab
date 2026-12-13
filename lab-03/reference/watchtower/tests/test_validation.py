"""Lab 02 validation tests."""

from __future__ import annotations

import json

from watchtower import (
    CLIP_PREFIX,
    DatasetStore,
    Settings,
    Storage,
    build_manifest,
    build_quality_report,
    sample_all_clips,
)


def _setup_curated(aws: Settings):
    storage = Storage(aws)
    storage.ensure_buckets()
    clips = [
        {"clip_id": "clip-0001", "camera_id": "cam-lb-01", "captured_at": "2026-03-02T07:14:00+00:00"},
        {"clip_id": "clip-0002", "camera_id": "cam-ent-01", "captured_at": "2026-03-02T08:02:15+00:00"},
    ]
    for clip in clips:
        key = f"{CLIP_PREFIX}{clip['camera_id']}/{clip['clip_id']}.json"
        storage.put_bytes(aws.raw_bucket, key, json.dumps(clip).encode("utf-8"))
    result = sample_all_clips(clips, aws, storage)
    manifest = build_manifest(
        aws,
        frame_keys=result["frame_keys"],
        label_keys=result["label_keys"],
        camera_ids=result["camera_ids"],
        clip_count=result["clip_count"],
    )
    store = DatasetStore(aws, storage)
    store.put_manifest(manifest)
    return aws, storage, store


def test_quality_report_passes_for_valid_dataset(aws: Settings) -> None:
    settings, storage, _ = _setup_curated(aws)
    report = build_quality_report(settings, storage)
    assert report["status"] == "pass"
    assert report["errors"] == []
    assert report["num_frames"] == 2 * settings.sample_frames_per_clip


def test_quality_report_fails_when_manifest_missing(aws: Settings) -> None:
    storage = Storage(aws)
    storage.ensure_buckets()
    report = build_quality_report(aws, storage)
    assert report["status"] == "fail"
    assert any("manifest missing" in e for e in report["errors"])