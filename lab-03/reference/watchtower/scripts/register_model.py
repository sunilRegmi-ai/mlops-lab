#!/usr/bin/env python3
"""Register and promote a WatchTower model for Lab 03."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from watchtower import ModelRegistry, Settings, Storage, load_dotenv, load_model_local  # noqa: E402


def _sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _dvc_lock_hash() -> str | None:
    lock = Path("dvc.lock")
    if not lock.exists():
        return None
    return _sha256(lock)


def main() -> int:
    load_dotenv()
    settings = Settings.from_env()
    storage = Storage(settings)
    registry = ModelRegistry(settings, storage)

    model_path = Path("models") / f"{settings.model_name}-{settings.model_version}" / "model.json"
    eval_path = Path("evidence/evaluation.json")
    train_path = Path("evidence/train.json")
    if not model_path.exists() or not eval_path.exists():
        print("error: missing model or evaluation evidence; run make train evaluate", file=sys.stderr)
        return 1

    model = load_model_local(model_path)
    evaluation = json.loads(eval_path.read_text(encoding="utf-8"))
    train = json.loads(train_path.read_text(encoding="utf-8")) if train_path.exists() else {}
    gate = evaluation.get("gate", {})
    if gate.get("status") != "pass":
        print("error: evaluation gate did not pass; refusing to promote", file=sys.stderr)
        return 1

    dvc_lock_hash = _dvc_lock_hash()
    model_card = {
        "model_name": settings.model_name,
        "model_version": settings.model_version,
        "dataset_version": settings.dataset_version,
        "backend": model.get("backend"),
        "run_id": train.get("run_id"),
        "git_commit": (train.get("params") or {}).get("git_commit"),
        "split_hash": evaluation.get("split_hash"),
        "dvc_lock_hash": dvc_lock_hash,
        "model_hash": _sha256(model_path),
        "metrics": evaluation.get("metrics", {}),
        "gate": gate,
        "intended_use": "Detect person/vehicle events in WatchTower CCTV frames.",
        "limitations": [
            "Baseline backend is a deterministic CPU reference model for synthetic frames.",
            "Use ultralytics backend on real labeled frames/GPU for production-quality detection.",
        ],
    }

    card_path = model_path.parent / "model-card.json"
    card_path.write_text(json.dumps(model_card, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    entry = registry.register(
        model_path=model_path,
        model_card=model_card,
        metrics=evaluation,
        run_id=train.get("run_id"),
        dvc_lock_hash=dvc_lock_hash,
    )
    promoted = registry.promote(settings.model_version, alias="production")
    registry.promote(settings.model_version, alias="staging")

    evidence = {
        "registered": entry,
        "production": promoted,
        "registry_key": settings.registry_key,
        "model_card": str(card_path),
    }
    Path("evidence/registry.json").write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"registered {settings.model_name}:{settings.model_version} hash={entry['model_hash']}")
    print(f"promoted production -> {settings.model_version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
