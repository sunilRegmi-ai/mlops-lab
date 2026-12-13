from __future__ import annotations

import json

from watchtower.config import CLIP_PREFIX
from watchtower.sampling import sample_all_clips
from watchtower.splits import build_splits
from watchtower.storage import Storage
from watchtower.training import evaluate_model, train_model


def _seed(storage: Storage, settings):
    clips = [
        {"clip_id": "clip-0001", "camera_id": "cam-lb-01", "captured_at": "2026-03-02T07:14:00+00:00"},
        {"clip_id": "clip-0002", "camera_id": "cam-lb-01", "captured_at": "2026-03-02T07:16:30+00:00"},
        {"clip_id": "clip-0003", "camera_id": "cam-ent-01", "captured_at": "2026-03-02T08:02:15+00:00"},
        {"clip_id": "clip-0004", "camera_id": "cam-ent-01", "captured_at": "2026-03-02T18:41:05+00:00"},
        {"clip_id": "clip-0005", "camera_id": "cam-park-01", "captured_at": "2026-03-02T23:07:45+00:00"},
    ]
    for clip in clips:
        key = f"{CLIP_PREFIX}{clip['camera_id']}/{clip['clip_id']}.json"
        storage.put_bytes(settings.raw_bucket, key, json.dumps(clip).encode("utf-8"))
    sample_all_clips(clips, settings, storage)
    return clips


def test_baseline_training_and_eval(aws) -> None:
    storage = Storage(aws)
    storage.ensure_buckets()
    clips = _seed(storage, aws)
    splits = build_splits(clips, aws)
    model = train_model(aws, storage, splits)
    assert model["backend"] == "baseline"
    assert "centroids" in model
    metrics = evaluate_model(aws, storage, model, splits, split="test")
    assert metrics["num_examples"] > 0
    assert 0.0 <= metrics["accuracy"] <= 1.0
    assert "per_day_night" in metrics
