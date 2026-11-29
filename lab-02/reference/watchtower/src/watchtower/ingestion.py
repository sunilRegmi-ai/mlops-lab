"""Ingestion helpers for Lab 02.

Reads clip metadata from raw storage and creates deterministic frame jobs.
"""

from __future__ import annotations

import json
from typing import Any

from .config import CLIP_PREFIX, Settings
from .events import EventBus
from .storage import Storage


def list_raw_clips(settings: Settings, storage: Storage) -> list[dict[str, Any]]:
    keys = [k for k in storage.list_keys(settings.raw_bucket, CLIP_PREFIX) if k.endswith(".json")]
    clips = []
    for key in sorted(keys):
        body = storage.get_bytes(settings.raw_bucket, key)
        clips.append(json.loads(body.decode("utf-8")))
    return clips


def build_frame_job(clip: dict[str, Any]) -> dict[str, Any]:
    return {
        "job_id": f"job-{clip['clip_id']}",
        "camera_id": clip["camera_id"],
        "clip_id": clip["clip_id"],
        "clip_key": f"{CLIP_PREFIX}{clip['camera_id']}/{clip['clip_id']}.json",
        "captured_at": clip["captured_at"],
        "source": clip.get("source", "seed"),
    }


def enqueue_clip_jobs(
    clips: list[dict[str, Any]], settings: Settings, bus: EventBus
) -> list[str]:
    ids = []
    for clip in clips:
        ids.append(bus.send(build_frame_job(clip)))
    return ids