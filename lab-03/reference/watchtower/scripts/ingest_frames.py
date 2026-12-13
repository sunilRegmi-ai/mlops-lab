#!/usr/bin/env python3
"""Ingest raw clip metadata and generate deterministic curated frames/labels.

This scaffold uses synthetic deterministic frame generation (no ffmpeg/OpenCV).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from watchtower import (  # noqa: E402
    DatasetStore,
    EventBus,
    Settings,
    Storage,
    build_manifest,
    enqueue_clip_jobs,
    list_raw_clips,
    load_dotenv,
    sample_all_clips,
)


def main() -> int:
    load_dotenv()
    settings = Settings.from_env()
    storage = Storage(settings)
    bus = EventBus(settings)
    store = DatasetStore(settings, storage)

    clips = list_raw_clips(settings, storage)
    if not clips:
        print("error: no raw clips found; run 'make seed' first", file=sys.stderr)
        return 1

    result = sample_all_clips(clips, settings, storage)
    source = settings.source_mode
    if clips:
        sources = {str(c.get("source", source)) for c in clips}
        source = sources.pop() if len(sources) == 1 else "mixed"
    manifest = build_manifest(
        settings,
        frame_keys=result["frame_keys"],
        label_keys=result["label_keys"],
        camera_ids=result["camera_ids"],
        clip_count=result["clip_count"],
        source=source,
    )
    manifest_key = store.put_manifest(manifest)
    out_dir = Path("data/datasets") / settings.dataset_version
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "manifest.json").write_text(__import__("json").dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    # Enqueue frame jobs (idempotent-ish in effect? SQS will get duplicates on rerun;
    # for scaffold we drain before enqueue to keep verify deterministic).
    try:
        bus.drain()
    except Exception:
        pass
    try:
        msg_ids = enqueue_clip_jobs(clips, settings, bus)
    except Exception as exc:
        print(f"warning: could not enqueue frame jobs: {exc}", file=sys.stderr)
        msg_ids = []

    print(f"ingest: {result['clip_count']} clips -> {len(result['frame_keys'])} frames")
    print(f"ingest: manifest -> s3://{settings.curated_bucket}/{manifest_key}")
    print(f"ingest: local manifest -> {out_dir / 'manifest.json'}")
    print(f"ingest: enqueued {len(msg_ids)} frame jobs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())