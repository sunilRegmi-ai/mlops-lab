"""Lab 02 dataset manifest and sampling tests."""

from __future__ import annotations

from watchtower import (
    CLIP_PREFIX,
    DatasetStore,
    Settings,
    Storage,
    build_manifest,
    sample_all_clips,
)


def _seed_raw_clips(storage: Storage, settings: Settings) -> list[dict]:
    clips = [
        {"clip_id": "clip-0001", "camera_id": "cam-lb-01", "captured_at": "2026-03-02T07:14:00+00:00"},
        {"clip_id": "clip-0002", "camera_id": "cam-lb-01", "captured_at": "2026-03-02T07:16:30+00:00"},
    ]
    for clip in clips:
        key = f"{CLIP_PREFIX}{clip['camera_id']}/{clip['clip_id']}.json"
        storage.put_bytes(settings.raw_bucket, key, b"{}", metadata={"camera-id": clip["camera_id"]})
        # overwrite with real json for ingestion helpers that parse
        import json

        storage.put_bytes(settings.raw_bucket, key, json.dumps(clip).encode("utf-8"))
    return clips


def test_sample_all_clips_is_deterministic(aws: Settings) -> None:
    storage = Storage(aws)
    storage.ensure_buckets()
    clips = _seed_raw_clips(storage, aws)

    r1 = sample_all_clips(clips, aws, storage)
    r2 = sample_all_clips(clips, aws, storage)

    assert r1["frame_keys"] == r2["frame_keys"]
    assert r1["label_keys"] == r2["label_keys"]
    assert len(r1["frame_keys"]) == len(clips) * aws.sample_frames_per_clip


def test_manifest_round_trip(aws: Settings) -> None:
    storage = Storage(aws)
    storage.ensure_buckets()
    clips = _seed_raw_clips(storage, aws)
    result = sample_all_clips(clips, aws, storage)
    manifest = build_manifest(
        aws,
        frame_keys=result["frame_keys"],
        label_keys=result["label_keys"],
        camera_ids=result["camera_ids"],
        clip_count=result["clip_count"],
    )

    store = DatasetStore(aws, storage)
    key = store.put_manifest(manifest)

    assert key == aws.manifest_key
    loaded = store.get_manifest()
    assert loaded is not None
    assert loaded["dataset_version"] == aws.dataset_version
    assert loaded["num_frames"] == len(result["frame_keys"])