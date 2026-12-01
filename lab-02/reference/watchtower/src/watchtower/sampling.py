"""Deterministic frame sampling/generation for Lab 02.

For the reference scaffold we generate tiny deterministic PPM frames from clip
metadata. This avoids ffmpeg/OpenCV system dependencies while preserving the
raw -> curated -> manifest contract.
"""

from __future__ import annotations

import json
from typing import Any

from .config import FRAME_PREFIX, LABEL_PREFIX, Settings
from .storage import Storage

# Simple deterministic 1x1 PPM images by label class for visual/debug variety.
_PPM_BY_CLASS = {
    "person": b"P6\n1 1\n255\n\xff\x00\x00",
    "vehicle": b"P6\n1 1\n255\n\x00\x00\xff",
    "none": b"P6\n1 1\n255\n\x80\x80\x80",
}


def frame_key(camera_id: str, clip_id: str, idx: int) -> str:
    return f"{FRAME_PREFIX}{camera_id}/{clip_id}_frame_{idx:03d}.ppm"


def label_key(camera_id: str, clip_id: str, idx: int) -> str:
    return f"{LABEL_PREFIX}{camera_id}/{clip_id}_frame_{idx:03d}.json"


def deterministic_label(camera_id: str, clip_id: str, idx: int, allowed: tuple[str, ...]) -> str:
    # Stable deterministic assignment based on IDs/index.
    if not allowed:
        return "person"
    seed = sum(ord(c) for c in f"{camera_id}:{clip_id}:{idx}")
    return allowed[seed % len(allowed)]


def sample_clip(
    clip: dict[str, Any], settings: Settings, storage: Storage
) -> tuple[list[str], list[str]]:
    """Generate deterministic frames+labels for one clip record. Returns (frame_keys, label_keys)."""
    camera_id = str(clip["camera_id"])
    clip_id = str(clip["clip_id"])
    captured_at = str(clip["captured_at"])
    n = max(1, int(settings.sample_frames_per_clip))
    frame_keys: list[str] = []
    label_keys: list[str] = []

    for idx in range(1, n + 1):
        label_class = deterministic_label(camera_id, clip_id, idx, settings.allowed_labels)
        fk = frame_key(camera_id, clip_id, idx)
        lk = label_key(camera_id, clip_id, idx)
        frame_bytes = _PPM_BY_CLASS.get(label_class, _PPM_BY_CLASS["none"])
        clip_source = str(clip.get("source", settings.source_mode))
        storage.put_bytes(
            settings.curated_bucket,
            fk,
            frame_bytes,
            metadata={"camera-id": camera_id, "clip-id": clip_id, "source": clip_source},
        )
        label_record = {
            "frame_key": fk,
            "camera_id": camera_id,
            "clip_id": clip_id,
            "frame_index": idx,
            "captured_at": captured_at,
            "labels": [{"class": label_class, "bbox": [0, 0, 1, 1]}],
            "label_source": "synthetic" if clip_source == "synthetic" else "derived",
            "label_schema_version": settings.label_schema_version,
        }
        storage.put_bytes(
            settings.curated_bucket,
            lk,
            json.dumps(label_record, indent=2, sort_keys=True).encode("utf-8"),
            metadata={"camera-id": camera_id, "clip-id": clip_id, "source": clip_source},
        )
        frame_keys.append(fk)
        label_keys.append(lk)
    return frame_keys, label_keys


def sample_all_clips(
    clips: list[dict[str, Any]], settings: Settings, storage: Storage
) -> dict[str, Any]:
    all_frames: list[str] = []
    all_labels: list[str] = []
    cameras: set[str] = set()
    for clip in clips:
        cameras.add(str(clip.get("camera_id", "")))
        fks, lks = sample_clip(clip, settings, storage)
        all_frames.extend(fks)
        all_labels.extend(lks)
    return {
        "camera_ids": sorted(cameras - {""}),
        "clip_count": len(clips),
        "frame_keys": all_frames,
        "label_keys": all_labels,
    }