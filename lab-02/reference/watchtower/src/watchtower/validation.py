"""Data quality checks for Lab 02 curated datasets."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from .config import Settings
from .dataset import DatasetStore
from .storage import Storage


class ValidationError(Exception):
    pass


def _is_iso8601_utc(value: str) -> bool:
    try:
        dt = datetime.fromisoformat(value)
    except Exception:
        return False
    return dt.tzinfo is not None and dt.utcoffset() is not None


def validate_manifest(manifest: dict[str, Any], settings: Settings) -> list[str]:
    errors: list[str] = []
    required = [
        "dataset_version",
        "created_at",
        "source_bucket",
        "curated_bucket",
        "camera_ids",
        "num_clips",
        "num_frames",
        "num_labels",
        "label_classes",
        "provenance",
    ]
    for field in required:
        if field not in manifest:
            errors.append(f"manifest missing field: {field}")
    if manifest.get("dataset_version") != settings.dataset_version:
        errors.append(
            f"dataset_version {manifest.get('dataset_version')!r} != {settings.dataset_version!r}"
        )
    created_at = manifest.get("created_at")
    if isinstance(created_at, str) and not _is_iso8601_utc(created_at):
        errors.append("manifest.created_at must be ISO-8601 with UTC offset")
    for field in ("num_clips", "num_frames", "num_labels"):
        value = manifest.get(field)
        if not isinstance(value, int) or value < 0:
            errors.append(f"manifest.{field} must be a non-negative integer")
    classes = manifest.get("label_classes", [])
    if not isinstance(classes, list) or not classes:
        errors.append("manifest.label_classes must be a non-empty list")
    else:
        bad = [c for c in classes if c not in settings.allowed_labels]
        if bad:
            errors.append(f"manifest.label_classes contains unsupported classes: {bad}")
    provenance = manifest.get("provenance")
    if not isinstance(provenance, dict):
        errors.append("manifest.provenance must be an object")
    return errors


def validate_labels(
    label_keys: list[str], settings: Settings, storage: Storage
) -> tuple[list[str], int]:
    errors: list[str] = []
    label_count = 0
    for key in label_keys:
        try:
            payload = json.loads(storage.get_bytes(settings.curated_bucket, key).decode("utf-8"))
        except Exception as exc:
            errors.append(f"label {key} is not valid JSON: {exc}")
            continue
        for field in ("frame_key", "camera_id", "captured_at", "labels", "label_source"):
            if field not in payload:
                errors.append(f"label {key} missing field: {field}")
        captured_at = payload.get("captured_at")
        if isinstance(captured_at, str) and not _is_iso8601_utc(captured_at):
            errors.append(f"label {key} has invalid captured_at: {captured_at!r}")
        labels = payload.get("labels", [])
        if not isinstance(labels, list):
            errors.append(f"label {key}.labels must be a list")
            continue
        label_count += len(labels)
        for item in labels:
            cls = item.get("class") if isinstance(item, dict) else None
            if cls not in settings.allowed_labels:
                errors.append(f"label {key} has unsupported class: {cls!r}")
    return errors, label_count


def build_quality_report(settings: Settings, storage: Storage | None = None) -> dict[str, Any]:
    storage = storage or Storage(settings)
    store = DatasetStore(settings, storage)
    errors: list[str] = []
    warnings: list[str] = []

    manifest = store.get_manifest()
    if manifest is None:
        errors.append(f"manifest missing: s3://{settings.curated_bucket}/{settings.manifest_key}")
        manifest = {}

    errors.extend(validate_manifest(manifest, settings)) if manifest else None

    frame_keys = store.list_frame_keys()
    label_keys = store.list_label_keys()

    if not frame_keys:
        errors.append("no curated frames found")
    if not label_keys:
        errors.append("no curated labels found")

    label_errors, label_count = validate_labels(label_keys, settings, storage)
    errors.extend(label_errors)

    # Check manifest counts against actual objects
    if manifest:
        if manifest.get("num_frames") != len(frame_keys):
            errors.append(
                f"manifest.num_frames={manifest.get('num_frames')} but found {len(frame_keys)} frame objects"
            )
        if manifest.get("num_labels") != len(label_keys):
            errors.append(
                f"manifest.num_labels={manifest.get('num_labels')} but found {len(label_keys)} label objects"
            )

    # Check every frame has a label file (simple 1:1 naming convention)
    frame_basenames = {k.rsplit("/", 1)[-1].rsplit(".", 1)[0] for k in frame_keys}
    label_basenames = {k.rsplit("/", 1)[-1].rsplit(".", 1)[0] for k in label_keys}
    missing_labels = sorted(frame_basenames - label_basenames)
    if missing_labels:
        errors.append(f"frames missing labels: {missing_labels[:5]}{'...' if len(missing_labels)>5 else ''}")
    extra_labels = sorted(label_basenames - frame_basenames)
    if extra_labels:
        warnings.append(f"labels without frames: {extra_labels[:5]}{'...' if len(extra_labels)>5 else ''}")

    report = {
        "dataset_version": settings.dataset_version,
        "manifest_key": settings.manifest_key,
        "quality_report_key": settings.quality_report_key,
        "num_frames": len(frame_keys),
        "num_label_files": len(label_keys),
        "num_label_records": label_count,
        "errors": errors,
        "warnings": warnings,
        "status": "pass" if not errors else "fail",
    }
    return report