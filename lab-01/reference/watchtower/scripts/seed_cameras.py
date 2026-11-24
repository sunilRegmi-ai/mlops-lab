#!/usr/bin/env python3
"""Create deterministic camera and clip data for Lab 01.

Fixed IDs and timestamps mean a re-run produces the same bytes, so diffs in
later labs stay meaningful. Requires `make bootstrap` to have run first.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from watchtower import CLIP_PREFIX, Catalog, Settings, Storage, load_dotenv  # noqa: E402

CAMERAS = [
    {
        "camera_id": "cam-lb-01",
        "site_id": "site-loading-bay",
        "name": "Loading bay north",
        "rtsp_url": "rtsp://10.20.0.11/stream1",
        "status": "active",
        "fps": 15,
        "resolution": "1920x1080",
    },
    {
        "camera_id": "cam-ent-01",
        "site_id": "site-main-entrance",
        "name": "Main entrance",
        "rtsp_url": "rtsp://10.20.1.11/stream1",
        "status": "active",
        "fps": 15,
        "resolution": "1920x1080",
    },
    {
        "camera_id": "cam-park-01",
        "site_id": "site-car-park",
        "name": "Car park east",
        "rtsp_url": "rtsp://10.20.2.11/stream1",
        "status": "active",
        "fps": 15,
        "resolution": "1920x1080",
    },
]

CLIPS = [
    {
        "clip_id": "clip-0001",
        "camera_id": "cam-lb-01",
        "captured_at": "2026-03-02T07:14:00+00:00",
        "duration_seconds": 12,
        "encoding": "h264",
        "source": "seed",
    },
    {
        "clip_id": "clip-0002",
        "camera_id": "cam-lb-01",
        "captured_at": "2026-03-02T07:16:30+00:00",
        "duration_seconds": 9,
        "encoding": "h264",
        "source": "seed",
    },
    {
        "clip_id": "clip-0003",
        "camera_id": "cam-ent-01",
        "captured_at": "2026-03-02T08:02:15+00:00",
        "duration_seconds": 15,
        "encoding": "h264",
        "source": "seed",
    },
    {
        "clip_id": "clip-0004",
        "camera_id": "cam-ent-01",
        "captured_at": "2026-03-02T18:41:05+00:00",
        "duration_seconds": 8,
        "encoding": "h264",
        "source": "seed",
    },
    {
        "clip_id": "clip-0005",
        "camera_id": "cam-park-01",
        "captured_at": "2026-03-02T23:07:45+00:00",
        "duration_seconds": 20,
        "encoding": "h264",
        "source": "seed",
    },
]


def clip_key(clip: dict) -> str:
    return f"{CLIP_PREFIX}{clip['camera_id']}/{clip['clip_id']}.json"


def main() -> int:
    load_dotenv()
    settings = Settings.from_env()
    storage = Storage(settings)
    catalog = Catalog(settings)

    missing_buckets = storage.missing_buckets()
    if missing_buckets:
        print(f"error: missing bucket(s): {', '.join(missing_buckets)}", file=sys.stderr)
        print("       run 'make bootstrap' first", file=sys.stderr)
        return 1

    missing_tables = [name for name in settings.tables if not catalog.table_exists(name)]
    if missing_tables:
        print(f"error: missing table(s): {', '.join(missing_tables)}", file=sys.stderr)
        print("       run 'make bootstrap' first", file=sys.stderr)
        return 1

    for camera in CAMERAS:
        catalog.put_camera(camera)
    print(f"seed: {len(CAMERAS)} cameras -> {settings.cameras_table}")

    for clip in CLIPS:
        body = json.dumps(clip, indent=2, sort_keys=True).encode("utf-8")
        storage.put_bytes(
            settings.raw_bucket,
            clip_key(clip),
            body,
            metadata={"camera-id": clip["camera_id"], "source": "seed"},
        )
    print(f"seed: {len(CLIPS)} clips -> s3://{settings.raw_bucket}/{CLIP_PREFIX}")

    print("seed: complete (deterministic, safe to re-run)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
