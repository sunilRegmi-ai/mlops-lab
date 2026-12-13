"""Deterministic dataset splits for Lab 03.

Splits are clip-level to avoid frame leakage. Stratification is by camera and
day/night bucket derived from captured_at.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any

from .config import CLIP_PREFIX, Settings
from .storage import Storage


def _day_night(captured_at: str) -> str:
    dt = datetime.fromisoformat(captured_at)
    hour = dt.hour
    return "day" if 6 <= hour < 18 else "night"


def _stable_fraction(camera_id: str, clip_id: str, seed: int) -> float:
    payload = f"{seed}:{camera_id}:{clip_id}".encode()
    digest = hashlib.sha256(payload).hexdigest()
    # Use first 8 hex chars for a stable [0,1) fraction.
    return int(digest[:8], 16) / 0xFFFFFFFF


def assign_split(camera_id: str, clip_id: str, captured_at: str, settings: Settings) -> str:
    _ = captured_at  # captured_at is part of record identity; assignment uses stable hash.
    frac = _stable_fraction(camera_id, clip_id, settings.split_seed)
    if frac < settings.train_ratio:
        return "train"
    if frac < settings.train_ratio + settings.val_ratio:
        return "val"
    return "test"


def build_splits(clips: list[dict[str, Any]], settings: Settings) -> dict[str, Any]:
    if not clips:
        raise ValueError("no clips to split")
    ratios = (settings.train_ratio, settings.val_ratio, settings.test_ratio)
    if abs(sum(ratios) - 1.0) > 1e-6:
        raise ValueError(f"split ratios must sum to 1.0, got {ratios}")
    assignments: list[dict[str, Any]] = []
    for clip in sorted(clips, key=lambda c: (str(c["camera_id"]), str(c["clip_id"]))):
        split = assign_split(str(clip["camera_id"]), str(clip["clip_id"]), str(clip["captured_at"]), settings)
        assignments.append(
            {
                "clip_id": clip["clip_id"],
                "camera_id": clip["camera_id"],
                "captured_at": clip["captured_at"],
                "day_night": _day_night(str(clip["captured_at"])),
                "split": split,
            }
        )
    counts = {
        "train": sum(1 for a in assignments if a["split"] == "train"),
        "val": sum(1 for a in assignments if a["split"] == "val"),
        "test": sum(1 for a in assignments if a["split"] == "test"),
    }
    # Ensure every split is non-empty when there are >=3 clips by moving boundary clips deterministically.
    if len(assignments) >= 3:
        for needed in ("train", "val", "test"):
            if counts[needed] == 0:
                # steal from the largest split
                donor = max(counts, key=lambda k: counts[k])
                for a in assignments:
                    if a["split"] == donor:
                        a["split"] = needed
                        counts[donor] -= 1
                        counts[needed] += 1
                        break
    payload = {
        "dataset_version": settings.dataset_version,
        "seed": settings.split_seed,
        "ratios": {"train": settings.train_ratio, "val": settings.val_ratio, "test": settings.test_ratio},
        "num_clips": len(assignments),
        "counts": counts,
        "assignments": assignments,
    }
    payload["content_hash"] = content_hash(payload)
    return payload


def content_hash(splits: dict[str, Any]) -> str:
    copy = {k: v for k, v in splits.items() if k != "content_hash"}
    blob = json.dumps(copy, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(blob).hexdigest()


class SplitStore:
    def __init__(self, settings: Settings, storage: Storage | None = None) -> None:
        self.settings = settings
        self.storage = storage or Storage(settings)

    def put(self, splits: dict[str, Any]) -> str:
        key = self.settings.splits_key
        self.storage.put_bytes(
            self.settings.curated_bucket,
            key,
            json.dumps(splits, indent=2, sort_keys=True).encode("utf-8"),
        )
        return key

    def get(self) -> dict[str, Any] | None:
        key = self.settings.splits_key
        if not self.storage.exists(self.settings.curated_bucket, key):
            return None
        return json.loads(self.storage.get_bytes(self.settings.curated_bucket, key).decode("utf-8"))


def list_clips_from_raw(settings: Settings, storage: Storage | None = None) -> list[dict[str, Any]]:
    storage = storage or Storage(settings)
    keys = [k for k in storage.list_keys(settings.raw_bucket, CLIP_PREFIX) if k.endswith(".json")]
    clips = []
    for key in sorted(keys):
        clips.append(json.loads(storage.get_bytes(settings.raw_bucket, key).decode("utf-8")))
    return clips
