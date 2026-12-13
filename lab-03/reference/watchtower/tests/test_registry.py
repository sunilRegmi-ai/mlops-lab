from __future__ import annotations

import json
from pathlib import Path

from watchtower.registry import ModelRegistry
from watchtower.storage import Storage


def test_registry_register_and_promote(aws, tmp_path: Path) -> None:
    storage = Storage(aws)
    storage.ensure_buckets()
    model_path = tmp_path / "model.json"
    model_path.write_text(json.dumps({"name": "m", "version": "v1"}), encoding="utf-8")
    reg = ModelRegistry(aws, storage)
    entry = reg.register(model_path=model_path, model_card={"k": "v"}, metrics={"accuracy": 1.0}, run_id="r1", dvc_lock_hash="sha256:abc")
    assert entry["model_hash"].startswith("sha256:")
    reg.promote("v1", "production")
    prod = reg.get_alias("production")
    assert prod is not None
    assert prod["version"] == "v1"
    assert prod["dvc_lock_hash"] == "sha256:abc"
