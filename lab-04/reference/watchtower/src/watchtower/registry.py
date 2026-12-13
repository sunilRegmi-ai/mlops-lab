"""Simple model registry for Lab 03.

Stores model artifacts and a registry record in S3 (wt-models) and locally in
evidence/. The registry captures the DVC hash so the promoted model can be
pulled and verified later (Lab 04).
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import Settings
from .storage import Storage


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_bytes(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def sha256_file(path: str | Path) -> str:
    return sha256_bytes(Path(path).read_bytes())


class ModelRegistry:
    def __init__(self, settings: Settings, storage: Storage | None = None) -> None:
        self.settings = settings
        self.storage = storage or Storage(settings)

    def _load(self) -> dict[str, Any]:
        key = self.settings.registry_key
        if not self.storage.exists(self.settings.models_bucket, key):
            return {"model_name": self.settings.model_name, "versions": [], "aliases": {}}
        return json.loads(self.storage.get_bytes(self.settings.models_bucket, key).decode("utf-8"))

    def _save(self, registry: dict[str, Any]) -> str:
        key = self.settings.registry_key
        self.storage.put_bytes(
            self.settings.models_bucket,
            key,
            json.dumps(registry, indent=2, sort_keys=True).encode("utf-8"),
        )
        return key

    def register(
        self,
        *,
        model_path: str | Path,
        model_card: dict[str, Any],
        metrics: dict[str, Any],
        run_id: str | None,
        dvc_lock_hash: str | None = None,
    ) -> dict[str, Any]:
        model_bytes = Path(model_path).read_bytes()
        model_hash = sha256_bytes(model_bytes)
        version = self.settings.model_version
        artifact_key = self.settings.model_artifact_key
        card_key = self.settings.model_card_key
        metrics_key = self.settings.model_metrics_key

        self.storage.put_bytes(self.settings.models_bucket, artifact_key, model_bytes)
        self.storage.put_bytes(
            self.settings.models_bucket,
            card_key,
            json.dumps(model_card, indent=2, sort_keys=True).encode("utf-8"),
        )
        self.storage.put_bytes(
            self.settings.models_bucket,
            metrics_key,
            json.dumps(metrics, indent=2, sort_keys=True).encode("utf-8"),
        )

        registry = self._load()
        entry = {
            "version": version,
            "artifact_key": artifact_key,
            "model_card_key": card_key,
            "metrics_key": metrics_key,
            "model_hash": model_hash,
            "dvc_lock_hash": dvc_lock_hash,
            "run_id": run_id,
            "dataset_version": self.settings.dataset_version,
            "registered_at": _utc_now(),
            "status": "candidate",
        }
        versions = [v for v in registry.get("versions", []) if v.get("version") != version]
        versions.append(entry)
        registry["versions"] = sorted(versions, key=lambda v: str(v["version"]))
        registry.setdefault("aliases", {})
        registry["updated_at"] = _utc_now()
        self._save(registry)
        return entry

    def promote(self, version: str, alias: str = "production") -> dict[str, Any]:
        registry = self._load()
        found = None
        for item in registry.get("versions", []):
            if item.get("version") == version:
                item["status"] = alias
                item["promoted_at"] = _utc_now()
                found = item
        if found is None:
            raise ValueError(f"version not found: {version}")
        registry.setdefault("aliases", {})[alias] = version
        registry["updated_at"] = _utc_now()
        self._save(registry)
        return found

    def get_alias(self, alias: str = "production") -> dict[str, Any] | None:
        registry = self._load()
        version = (registry.get("aliases") or {}).get(alias)
        if not version:
            return None
        for item in registry.get("versions", []):
            if item.get("version") == version:
                return item
        return None

    def get(self) -> dict[str, Any]:
        return self._load()
