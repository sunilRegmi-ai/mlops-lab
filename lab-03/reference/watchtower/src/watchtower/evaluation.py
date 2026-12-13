"""Evaluation and quality gates for Lab 03."""

from __future__ import annotations

from typing import Any

from .config import Settings


def evaluate_gate(metrics: dict[str, Any], settings: Settings) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    accuracy = metrics.get("accuracy")
    macro_recall = metrics.get("macro_recall")
    num_examples = metrics.get("num_examples", 0)

    if not isinstance(num_examples, int) or num_examples <= 0:
        errors.append("evaluation has no examples")
    if isinstance(accuracy, (int, float)):
        if accuracy < settings.min_map50:
            errors.append(f"accuracy {accuracy:.4f} < min_map50 {settings.min_map50:.4f}")
    else:
        warnings.append("accuracy missing; gate skipped for accuracy")

    # slice checks
    for group in ("per_day_night", "per_camera"):
        for name, value in (metrics.get(group) or {}).items():
            recall_proxy = value.get("recall_proxy") if isinstance(value, dict) else None
            if isinstance(recall_proxy, (int, float)) and recall_proxy < settings.min_slice_recall:
                errors.append(
                    f"slice {group}.{name} recall_proxy {recall_proxy:.4f} < {settings.min_slice_recall:.4f}"
                )

    # class coverage check
    per_class = metrics.get("per_class") or {}
    if per_class:
        missing = [name for name in settings.allowed_labels if name not in per_class]
        if missing:
            warnings.append(f"classes missing from evaluation: {missing}")

    return {
        "status": "pass" if not errors else "fail",
        "errors": errors,
        "warnings": warnings,
        "thresholds": {
            "min_map50": settings.min_map50,
            "min_slice_recall": settings.min_slice_recall,
        },
    }


def build_evaluation_report(
    *,
    settings: Settings,
    model: dict[str, Any],
    splits: dict[str, Any],
    metrics_by_split: dict[str, dict[str, Any]],
    run_id: str | None = None,
) -> dict[str, Any]:
    test_metrics = metrics_by_split.get("test") or {}
    gate = evaluate_gate(test_metrics, settings)
    return {
        "model_name": settings.model_name,
        "model_version": settings.model_version,
        "dataset_version": settings.dataset_version,
        "backend": model.get("backend"),
        "run_id": run_id,
        "split_hash": splits.get("content_hash"),
        "metrics": metrics_by_split,
        "gate": gate,
    }
