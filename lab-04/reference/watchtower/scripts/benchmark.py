#!/usr/bin/env python3
"""Simple latency/throughput benchmark for Lab 04."""

from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from watchtower import DatasetStore, Settings, Storage, load_dotenv, load_promoted_model, predict_from_s3  # noqa: E402


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    values = sorted(values)
    idx = min(len(values) - 1, int(round((p / 100.0) * (len(values) - 1))))
    return round(values[idx], 3)


def main() -> int:
    load_dotenv()
    settings = Settings.from_env()
    storage = Storage(settings)
    store = DatasetStore(settings, storage)
    model, entry = load_promoted_model(settings, storage)

    frame_keys = store.list_frame_keys()
    if not frame_keys:
        print("error: no curated frames found", file=sys.stderr)
        return 1
    # repeat to get a small sample
    sample = (frame_keys * 10)[:50]

    latencies = []
    t0 = time.perf_counter()
    for key in sample:
        s = time.perf_counter()
        predict_from_s3(model, settings, key, storage)
        latencies.append((time.perf_counter() - s) * 1000)
    total_s = time.perf_counter() - t0

    report = {
        "model_name": model.get("name"),
        "model_version": model.get("version"),
        "model_hash": entry.get("model_hash"),
        "num_requests": len(sample),
        "total_seconds": round(total_s, 4),
        "throughput_rps": round(len(sample) / total_s, 3) if total_s else None,
        "latency_ms": {
            "min": round(min(latencies), 3),
            "mean": round(statistics.mean(latencies), 3),
            "p50": percentile(latencies, 50),
            "p95": percentile(latencies, 95),
            "max": round(max(latencies), 3),
        },
    }
    Path("evidence").mkdir(parents=True, exist_ok=True)
    Path("evidence/benchmark.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"benchmark n={len(sample)} p95_ms={report['latency_ms']['p95']} rps={report['throughput_rps']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
