#!/usr/bin/env python3
"""Build the Lab 02 DuckDB warehouse from curated objects (ELT)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from watchtower import Settings, Storage, build_warehouse, load_dotenv  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=None, help="DuckDB file (default: WT_WAREHOUSE_PATH)")
    parser.add_argument("--report", default="evidence/warehouse-report.json")
    args = parser.parse_args()

    load_dotenv()
    settings = Settings.from_env()
    storage = Storage(settings)

    summary = build_warehouse(settings, storage, db_path=args.db)

    out = Path(args.report)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(f"warehouse: db -> {summary['db_path']}")
    counts = summary["tables"]
    print(f"warehouse: frames={counts['frames']} manifests={counts['dataset_manifests']}")
    print("warehouse: class share")
    for row in summary["by_class"]:
        print(f"  {row['label_class']:<10} {row['frames']:>4} frames  {row['pct']:>5}%")
    print("warehouse: frames per camera/class")
    for row in summary["by_camera_class"]:
        print(f"  {row['camera_id']:<14} {row['label_class']:<10} {row['frames']:>3}")
    print(f"warehouse: report -> {out}")

    if not summary["consistent"]:
        facts = summary["manifest_vs_facts"]
        print(
            "warehouse: FAIL manifest "
            f"frames={facts['manifest_frames']} labels={facts['manifest_labels']} "
            f"!= warehouse frames={facts['warehouse_frames']} labels={facts['warehouse_labels']}",
            file=sys.stderr,
        )
        return 1
    print("warehouse: manifest and warehouse agree")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
