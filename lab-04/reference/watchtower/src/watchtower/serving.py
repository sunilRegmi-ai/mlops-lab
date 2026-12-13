"""Model serving helpers for Lab 04."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import Settings
from .registry import ModelRegistry
from .storage import Storage
from .training import _read_ppm_rgb, predict_baseline


def load_promoted_model(settings: Settings, storage: Storage | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    storage = storage or Storage(settings)
    registry = ModelRegistry(settings, storage)
    entry = registry.get_alias("production")
    if not entry:
        raise RuntimeError("no production model in registry; run lab-03 register")
    model_bytes = storage.get_bytes(settings.models_bucket, str(entry["artifact_key"]))
    model = json.loads(model_bytes.decode("utf-8"))
    return model, entry


def load_local_model(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def predict_frame(model: dict[str, Any], frame_bytes: bytes) -> dict[str, Any]:
    if model.get("backend") == "baseline" or model.get("type") == "baseline-centroid":
        rgb = _read_ppm_rgb(frame_bytes)
        pred = predict_baseline(model, rgb)
        # deterministic pseudo-score from distance
        return {"class": pred, "rgb": list(rgb), "backend": model.get("backend")}
    raise RuntimeError(f"unsupported serving backend for this reference: {model.get('backend')}")


def predict_from_s3(model: dict[str, Any], settings: Settings, frame_key: str, storage: Storage | None = None) -> dict[str, Any]:
    storage = storage or Storage(settings)
    frame_bytes = storage.get_bytes(settings.curated_bucket, frame_key)
    result = predict_frame(model, frame_bytes)
    result["frame_key"] = frame_key
    return result
