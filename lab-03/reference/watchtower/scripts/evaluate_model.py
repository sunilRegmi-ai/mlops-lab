#!/usr/bin/env python3
"""Evaluate a trained WatchTower model and apply quality gates."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from watchtower import (  # noqa: E402
    Settings,
    SplitStore,
    Storage,
    build_evaluation_report,
    evaluate_model,
    load_dotenv,
    load_model_local,
)


def main() -> int:
    load_dotenv()
    settings = Settings.from_env()
    storage = Storage(settings)
    split_store = SplitStore(settings, storage)

    model_path = Path("models") / f"{settings.model_name}-{settings.model_version}" / "model.json"
    if not model_path.exists():
        print(f"error: model not found: {model_path}; run make train", file=sys.stderr)
        return 1
    model = load_model_local(model_path)

    # Prefer the DVC-versioned local inputs, then fall back to the curated bucket.
    local_splits = Path("data/datasets") / settings.dataset_version / "splits.json"
    if local_splits.exists():
        splits = json.loads(local_splits.read_text(encoding="utf-8"))
    else:
        splits = split_store.get()
    if splits is None:
        print("error: splits not found; run make split", file=sys.stderr)
        return 1

    metrics_by_split = {}
    for split in ("train", "val", "test"):
        metrics_by_split[split] = evaluate_model(settings, storage, model, splits, split=split)

    run_id = None
    train_record = Path("evidence/train.json")
    if train_record.exists():
        run_id = json.loads(train_record.read_text(encoding="utf-8")).get("run_id")

    report = build_evaluation_report(
        settings=settings,
        model=model,
        splits=splits,
        metrics_by_split=metrics_by_split,
        run_id=run_id,
    )

    Path("evidence").mkdir(parents=True, exist_ok=True)
    Path("evidence/evaluation.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    Path("evidence/metrics.json").write_text(json.dumps(report["metrics"]["test"], indent=2, sort_keys=True) + "\n", encoding="utf-8")
    # model-local copy for DVC packaging
    model_dir = model_path.parent
    (model_dir / "metrics.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    gate = report["gate"]
    print(f"evaluation status={gate['status']} test_accuracy={report['metrics']['test'].get('accuracy')}")
    if gate["errors"]:
        for err in gate["errors"]:
            print(f" - {err}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
