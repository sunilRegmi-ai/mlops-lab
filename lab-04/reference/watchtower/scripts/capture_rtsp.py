#!/usr/bin/env python3
"""Capture short clips from RTSP sources and write clip metadata to wt-raw.

Hybrid Lab 02 path: real Raspberry Pi/camera RTSP -> raw clip metadata contract.
Downstream `make ingest` / `make validate` / `make verify` remain unchanged.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from watchtower import Settings, Storage, load_dotenv  # noqa: E402
from watchtower.rtsp import RtspCaptureError, capture_rtsp_sources  # noqa: E402


def main() -> int:
    load_dotenv()
    settings = Settings.from_env()
    storage = Storage(settings)

    missing_buckets = storage.missing_buckets()
    if missing_buckets:
        print(f"error: missing bucket(s): {', '.join(missing_buckets)}", file=sys.stderr)
        print("       run 'make bootstrap' first", file=sys.stderr)
        return 1

    try:
        captured = capture_rtsp_sources(settings, storage)
    except RtspCaptureError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f"capture: {len(captured)} RTSP clips -> s3://{settings.raw_bucket}/clips/")
    for item in captured:
        print(f"  - {item['camera_id']} {item['clip_id']} {item['captured_at']}")
    print("capture: complete (run 'make ingest' to build curated dataset)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
