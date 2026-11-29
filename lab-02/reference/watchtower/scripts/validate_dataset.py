#!/usr/bin/env python3
"""Run Lab 02 data quality checks and write quality report."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from watchtower import DatasetStore, Settings, Storage, build_quality_report, load_dotenv  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="evidence/quality-report.json")
    args = parser.parse_args()

    load_dotenv()
    settings = Settings.from_env()
    storage = Storage(settings)
    store = DatasetStore(settings, storage)

    report = build_quality_report(settings, storage)
    key = store.put_quality_report(report)

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(f"validate: report -> s3://{settings.curated_bucket}/{key}")
    print(f"validate: local -> {out}")
    print(f"validate: status={report['status']} errors={len(report['errors'])} warnings={len(report['warnings'])}")
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())