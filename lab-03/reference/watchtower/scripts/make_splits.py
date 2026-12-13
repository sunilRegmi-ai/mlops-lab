#!/usr/bin/env python3
"""Create deterministic train/val/test splits for Lab 03."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from watchtower import DatasetStore, Settings, SplitStore, Storage, build_splits, list_clips_from_raw, load_dotenv  # noqa: E402


def main() -> int:
    load_dotenv()
    settings = Settings.from_env()
    storage = Storage(settings)
    store = SplitStore(settings, storage)
    ds = DatasetStore(settings, storage)

    clips = list_clips_from_raw(settings, storage)
    if not clips:
        print("error: no raw clips found; run make seed (and make capture for rtsp mode)", file=sys.stderr)
        return 1

    splits = build_splits(clips, settings)
    key = store.put(splits)

    out_dir = Path("data/datasets") / settings.dataset_version
    out_dir.mkdir(parents=True, exist_ok=True)
    local_path = out_dir / "splits.json"
    local_path.write_text(json.dumps(splits, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    # also persist manifest locally for DVC tracking
    manifest = ds.get_manifest()
    if manifest:
        (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    evidence = Path("evidence/splits.json")
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.write_text(json.dumps(splits, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(f"wrote s3://{settings.curated_bucket}/{key}")
    print(f"wrote {local_path}")
    print(f"clips={splits['num_clips']} counts={splits['counts']} hash={splits['content_hash']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
