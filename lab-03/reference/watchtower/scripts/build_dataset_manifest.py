#!/usr/bin/env python3
"""Build/rebuild the Lab 02 dataset manifest from curated objects."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from watchtower import (  # noqa: E402
    DatasetStore,
    Settings,
    Storage,
    build_manifest,
    list_raw_clips,
    load_dotenv,
)


def main() -> int:
    load_dotenv()
    settings = Settings.from_env()
    storage = Storage(settings)
    store = DatasetStore(settings, storage)

    clips = list_raw_clips(settings, storage)
    frame_keys = store.list_frame_keys()
    label_keys = store.list_label_keys()
    camera_ids = sorted({str(c.get("camera_id")) for c in clips if c.get("camera_id")})

    source = settings.source_mode
    if clips:
        sources = {str(c.get("source", source)) for c in clips}
        source = sources.pop() if len(sources) == 1 else "mixed"
    manifest = build_manifest(
        settings,
        frame_keys=frame_keys,
        label_keys=label_keys,
        camera_ids=camera_ids,
        clip_count=len(clips),
        source=source,
    )
    key = store.put_manifest(manifest)
    out_dir = Path("data/datasets") / settings.dataset_version
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "manifest.json").write_text(__import__("json").dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"manifest: s3://{settings.curated_bucket}/{key}")
    print(f"manifest: {len(frame_keys)} frames, {len(label_keys)} labels, {len(clips)} clips")
    print(f"local: {out_dir / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())