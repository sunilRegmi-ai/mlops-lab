#!/usr/bin/env python3
"""Batch scoring for Lab 04."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from watchtower import DatasetStore, Settings, Storage, load_dotenv, load_promoted_model, predict_from_s3  # noqa: E402


def main() -> int:
    load_dotenv()
    settings = Settings.from_env()
    storage = Storage(settings)
    store = DatasetStore(settings, storage)
    model, entry = load_promoted_model(settings, storage)

    frame_keys = store.list_frame_keys()[:20]
    if not frame_keys:
        print("error: no curated frames found", file=sys.stderr)
        return 1

    results = []
    t0 = time.perf_counter()
    for key in frame_keys:
        pred = predict_from_s3(model, settings, key, storage)
        results.append(pred)
    total_ms = round((time.perf_counter() - t0) * 1000, 3)

    report = {
        "model_name": model.get("name"),
        "model_version": model.get("version"),
        "model_hash": entry.get("model_hash"),
        "num_frames": len(results),
        "total_ms": total_ms,
        "avg_ms": round(total_ms / max(1, len(results)), 3),
        "predictions": results,
    }
    Path("evidence").mkdir(parents=True, exist_ok=True)
    Path("evidence/batch-score.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"batch scored {len(results)} frames avg_ms={report['avg_ms']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
