"""Dataset manifest and provenance helpers for Lab 02.

The manifest is the contract Lab 03 consumes. It describes what data exists,
where it came from, and how to reproduce it.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from .config import FRAME_PREFIX, LABEL_PREFIX, Settings
from .storage import Storage


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def build_manifest(
    settings: Settings,
    *,
    frame_keys: list[str],
    label_keys: list[str],
    camera_ids: list[str],
    clip_count: int,
    source: str = "synthetic",
) -> dict[str, Any]:
    """Build a deterministic-ish manifest (timestamps are caller-controlled in tests)."""
    label_classes = sorted(set(settings.allowed_labels))
    return {
        "dataset_version": settings.dataset_version,
        "created_at": utc_now_iso(),
        "source_bucket": settings.raw_bucket,
        "curated_bucket": settings.curated_bucket,
        "camera_ids": sorted(set(camera_ids)),
        "num_clips": clip_count,
        "num_frames": len(frame_keys),
        "num_labels": len(label_keys),
        "label_classes": label_classes,
        "label_schema_version": settings.label_schema_version,
        "frame_prefix": FRAME_PREFIX,
        "label_prefix": LABEL_PREFIX,
        "provenance": {
            "generator": "scripts/build_dataset_manifest.py",
            "lab": "lab-02",
            "source": source,
            "deterministic": True,
        },
    }


class DatasetStore:
    """Read/write dataset manifests and reports in curated storage."""

    def __init__(self, settings: Settings, storage: Storage | None = None) -> None:
        self.settings = settings
        self.storage = storage or Storage(settings)

    def put_manifest(self, manifest: dict[str, Any]) -> str:
        key = self.settings.manifest_key
        body = json.dumps(manifest, indent=2, sort_keys=True).encode("utf-8")
        self.storage.put_bytes(self.settings.curated_bucket, key, body)
        return key

    def get_manifest(self) -> dict[str, Any] | None:
        key = self.settings.manifest_key
        if not self.storage.exists(self.settings.curated_bucket, key):
            return None
        body = self.storage.get_bytes(self.settings.curated_bucket, key)
        return json.loads(body.decode("utf-8"))

    def put_quality_report(self, report: dict[str, Any]) -> str:
        key = self.settings.quality_report_key
        body = json.dumps(report, indent=2, sort_keys=True).encode("utf-8")
        self.storage.put_bytes(self.settings.curated_bucket, key, body)
        return key

    def get_quality_report(self) -> dict[str, Any] | None:
        key = self.settings.quality_report_key
        if not self.storage.exists(self.settings.curated_bucket, key):
            return None
        body = self.storage.get_bytes(self.settings.curated_bucket, key)
        return json.loads(body.decode("utf-8"))

    def list_frame_keys(self) -> list[str]:
        return sorted(self.storage.list_keys(self.settings.curated_bucket, FRAME_PREFIX))

    def list_label_keys(self) -> list[str]:
        return sorted(self.storage.list_keys(self.settings.curated_bucket, LABEL_PREFIX))