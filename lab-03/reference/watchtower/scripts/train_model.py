#!/usr/bin/env python3
"""Train a WatchTower model for Lab 03."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from watchtower import (  # noqa: E402
    DatasetStore,
    Settings,
    SplitStore,
    Storage,
    evaluate_model,
    load_dotenv,
    log_training_run,
    save_model_local,
    train_model,
)


def _git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        return "unknown"


def main() -> int:
    load_dotenv()
    settings = Settings.from_env()
    storage = Storage(settings)
    split_store = SplitStore(settings, storage)
    ds = DatasetStore(settings, storage)

    # The DVC stage depends on the versioned local inputs, so prefer them and
    # fall back to the curated bucket for ad hoc runs.
    local_splits = Path("data/datasets") / settings.dataset_version / "splits.json"
    local_manifest = Path("data/datasets") / settings.dataset_version / "manifest.json"
    if local_splits.exists():
        splits = json.loads(local_splits.read_text(encoding="utf-8"))
    else:
        splits = split_store.get()
    if splits is None:
        print("error: splits not found; run make split", file=sys.stderr)
        return 1

    model = train_model(settings, storage, splits)
    model_dir = Path("models") / f"{settings.model_name}-{settings.model_version}"
    model_dir.mkdir(parents=True, exist_ok=True)
    model_path = model_dir / "model.json"
    save_model_local(model, model_path)

    if local_manifest.exists():
        manifest = json.loads(local_manifest.read_text(encoding="utf-8"))
    else:
        manifest = ds.get_manifest() or {}
    val_metrics = evaluate_model(settings, storage, model, splits, split="val")
    params = {
        "model_name": settings.model_name,
        "model_version": settings.model_version,
        "dataset_version": settings.dataset_version,
        "backend": model.get("backend"),
        "split_seed": settings.split_seed,
        "train_ratio": settings.train_ratio,
        "val_ratio": settings.val_ratio,
        "test_ratio": settings.test_ratio,
        "num_clips": splits.get("num_clips"),
        "manifest_created_at": manifest.get("created_at"),
        "git_commit": _git_commit(),
    }
    artifacts = [str(model_path)]
    if local_manifest.exists():
        artifacts.append(str(local_manifest))
    if local_splits.exists():
        artifacts.append(str(local_splits))

    run_id = log_training_run(settings, model=model, metrics=val_metrics, params=params, artifacts=artifacts)

    record = {
        "run_id": run_id,
        "params": params,
        "val_metrics": val_metrics,
        "model_path": str(model_path),
        "model": {k: v for k, v in model.items() if k != "centroids"},
        "model_hash": __import__("hashlib").sha256(model_path.read_bytes()).hexdigest(),
    }
    Path("evidence").mkdir(parents=True, exist_ok=True)
    Path("evidence/train.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"trained backend={model.get('backend')} run_id={run_id}")
    print(f"model={model_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
