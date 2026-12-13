"""MLflow tracking helpers for Lab 03."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import Settings


def _import_mlflow():
    import mlflow  # type: ignore

    return mlflow


def configure_mlflow(settings: Settings):
    mlflow = _import_mlflow()
    mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
    mlflow.set_experiment(settings.mlflow_experiment)
    return mlflow


def log_training_run(
    settings: Settings,
    *,
    model: dict[str, Any],
    metrics: dict[str, Any],
    params: dict[str, Any],
    artifacts: list[str] | None = None,
    tags: dict[str, str] | None = None,
) -> str:
    try:
        mlflow = configure_mlflow(settings)
    except Exception as exc:
        # Keep the lab runnable even when MLflow is not installed.
        run_id = f"local-{settings.model_name}-{settings.model_version}"
        summary = Path("evidence/mlflow-model-summary.json")
        summary.parent.mkdir(parents=True, exist_ok=True)
        summary.write_text(json.dumps({"run_id": run_id, "skipped": str(exc), "params": params, "metrics": metrics}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return run_id
    with mlflow.start_run(run_name=f"{settings.model_name}-{settings.model_version}") as run:
        mlflow.log_params({k: str(v) for k, v in params.items()})
        flat_metrics = {}
        for key in ("accuracy", "macro_recall", "num_examples"):
            if key in metrics and isinstance(metrics[key], (int, float)):
                flat_metrics[key] = float(metrics[key])
        # per-day/night and per-class recall proxies
        for group_name in ("per_day_night", "per_class", "per_camera"):
            for name, value in (metrics.get(group_name) or {}).items():
                if isinstance(value, dict) and "recall_proxy" in value:
                    flat_metrics[f"{group_name}.{name}.recall_proxy"] = float(value["recall_proxy"])
        if flat_metrics:
            mlflow.log_metrics(flat_metrics)
        mlflow.set_tags(
            {
                "lab": "lab-03",
                "model_name": settings.model_name,
                "model_version": settings.model_version,
                "dataset_version": settings.dataset_version,
                **(tags or {}),
            }
        )
        for artifact in artifacts or []:
            p = Path(artifact)
            if p.exists():
                mlflow.log_artifact(str(p))
        # also log model summary
        summary = Path("evidence/mlflow-model-summary.json")
        summary.parent.mkdir(parents=True, exist_ok=True)
        summary.write_text(json.dumps(model, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        mlflow.log_artifact(str(summary))
        return run.info.run_id
