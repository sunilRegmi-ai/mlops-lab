"""Model training for Lab 03.

Backends:
- baseline: deterministic centroid classifier over frame pixels (CPU, no GPU).
- ultralytics: YOLOv8n fine-tuning (requires ultralytics + real images).
- auto: use ultralytics when available, otherwise baseline.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import FRAME_PREFIX, LABEL_PREFIX, Settings
from .storage import Storage


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _read_ppm_rgb(data: bytes) -> tuple[int, int, int]:
    # Minimal PPM (P6) parser for tiny generated frames.
    # Format: P6\nW H\n255\n<rgb...>
    parts = data.split(b"\n", 3)
    if len(parts) < 4 or parts[0] != b"P6":
        raise ValueError("unsupported frame format; expected binary PPM (P6)")
    pixel = parts[3]
    if len(pixel) < 3:
        raise ValueError("PPM pixel data too short")
    return (pixel[0], pixel[1], pixel[2])


def _load_examples(settings: Settings, storage: Storage, split: str, splits: dict[str, Any]) -> list[dict[str, Any]]:
    assignment = {a["clip_id"]: a for a in splits.get("assignments", [])}
    wanted = {cid for cid, a in assignment.items() if a["split"] == split}
    label_keys = [k for k in storage.list_keys(settings.curated_bucket, LABEL_PREFIX) if k.endswith(".json")]
    examples = []
    for key in sorted(label_keys):
        payload = json.loads(storage.get_bytes(settings.curated_bucket, key).decode("utf-8"))
        clip_id = str(payload["clip_id"])
        if clip_id not in wanted:
            continue
        frame_key = str(payload["frame_key"])
        frame_bytes = storage.get_bytes(settings.curated_bucket, frame_key)
        rgb = _read_ppm_rgb(frame_bytes)
        labels = payload.get("labels", [])
        cls = labels[0]["class"] if labels else "none"
        a = assignment[clip_id]
        examples.append(
            {
                "frame_key": frame_key,
                "label_key": key,
                "clip_id": clip_id,
                "camera_id": str(payload["camera_id"]),
                "captured_at": str(payload.get("captured_at", a["captured_at"])),
                "day_night": a["day_night"],
                "split": split,
                "rgb": rgb,
                "class": cls,
            }
        )
    return examples


def _centroid(values: list[tuple[int, int, int]]) -> list[float]:
    n = len(values)
    return [sum(v[i] for v in values) / n for i in range(3)]


def train_baseline(settings: Settings, storage: Storage, splits: dict[str, Any]) -> dict[str, Any]:
    train = _load_examples(settings, storage, "train", splits)
    if not train:
        raise ValueError("no training examples found")
    by_class: dict[str, list[tuple[int, int, int]]] = {}
    for ex in train:
        by_class.setdefault(ex["class"], []).append(ex["rgb"])
    centroids = {cls: _centroid(vals) for cls, vals in sorted(by_class.items())}
    model = {
        "type": "baseline-centroid",
        "name": settings.model_name,
        "version": settings.model_version,
        "dataset_version": settings.dataset_version,
        "classes": sorted(centroids),
        "centroids": centroids,
        "trained_at": _utc_now(),
        "backend": "baseline",
    }
    return model


def predict_baseline(model: dict[str, Any], rgb: tuple[int, int, int]) -> str:
    centroids: dict[str, list[float]] = model["centroids"]
    best_cls = None
    best_dist = None
    for cls, c in centroids.items():
        dist = sum((rgb[i] - c[i]) ** 2 for i in range(3))
        if best_dist is None or dist < best_dist:
            best_dist = dist
            best_cls = cls
    return best_cls or "none"


def evaluate_baseline(model: dict[str, Any], examples: list[dict[str, Any]]) -> dict[str, Any]:
    if not examples:
        return {"num_examples": 0, "accuracy": 0.0, "slices": {}}
    correct = 0
    by_slice: dict[str, dict[str, int]] = {}
    for ex in examples:
        pred = predict_baseline(model, ex["rgb"])
        ok = pred == ex["class"]
        correct += int(ok)
        for slice_name in (f"camera:{ex['camera_id']}", f"day_night:{ex['day_night']}", f"class:{ex['class']}"):
            s = by_slice.setdefault(slice_name, {"total": 0, "correct": 0})
            s["total"] += 1
            s["correct"] += int(ok)
    slices = {
        name: {
            "total": v["total"],
            "correct": v["correct"],
            "recall_proxy": round(v["correct"] / v["total"], 4),
        }
        for name, v in sorted(by_slice.items())
    }
    # per-class recall is the real slice metric; camera/day_night are accuracy slices
    per_class = {k.split(":", 1)[1]: v for k, v in slices.items() if k.startswith("class:")}
    per_camera = {k.split(":", 1)[1]: v for k, v in slices.items() if k.startswith("camera:")}
    per_day_night = {k.split(":", 1)[1]: v for k, v in slices.items() if k.startswith("day_night:")}
    macro_recall = round(sum(v["recall_proxy"] for v in per_class.values()) / max(1, len(per_class)), 4)
    return {
        "num_examples": len(examples),
        "accuracy": round(correct / len(examples), 4),
        "macro_recall": macro_recall,
        "per_class": per_class,
        "per_camera": per_camera,
        "per_day_night": per_day_night,
    }


def train_model(settings: Settings, storage: Storage, splits: dict[str, Any]) -> dict[str, Any]:
    backend = settings.train_backend
    if backend == "auto":
        backend = "ultralytics" if _ultralytics_available() else "baseline"
    if backend == "ultralytics":
        return train_ultralytics(settings, storage, splits)
    return train_baseline(settings, storage, splits)


def _ultralytics_available() -> bool:
    try:
        import ultralytics  # noqa: F401

        return True
    except Exception:
        return False


def train_ultralytics(settings: Settings, storage: Storage, splits: dict[str, Any]) -> dict[str, Any]:
    """Minimal ultralytics path. Requires real image dataset layout.

    For the synthetic 1x1 PPM reference this is not the default; it exists so the
    same contract can run on real frames/GPU.
    """
    try:
        from ultralytics import YOLO  # type: ignore
    except Exception as exc:  # pragma: no cover - optional dep
        raise RuntimeError(
            "ultralytics backend requested but ultralytics is not installed. "
            "Install with pip install -e '.[train]' or use WT_TRAIN_BACKEND=baseline."
        ) from exc

    # Export curated frames/labels to a local YOLO dataset layout.
    root = Path("data/yolo")
    for split in ("train", "val", "test"):
        (root / "images" / split).mkdir(parents=True, exist_ok=True)
        (root / "labels" / split).mkdir(parents=True, exist_ok=True)
    assignment = {a["clip_id"]: a["split"] for a in splits.get("assignments", [])}
    label_keys = [k for k in storage.list_keys(settings.curated_bucket, LABEL_PREFIX) if k.endswith(".json")]
    names = list(settings.allowed_labels)
    for key in sorted(label_keys):
        payload = json.loads(storage.get_bytes(settings.curated_bucket, key).decode("utf-8"))
        clip_id = str(payload["clip_id"])
        split = assignment.get(clip_id)
        if split not in ("train", "val", "test"):
            continue
        frame_key = str(payload["frame_key"])
        frame_bytes = storage.get_bytes(settings.curated_bucket, frame_key)
        stem = Path(frame_key).stem
        img_path = root / "images" / split / f"{stem}.ppm"
        img_path.write_bytes(frame_bytes)
        lines = []
        for item in payload.get("labels", []):
            cls = item.get("class")
            if cls not in names:
                continue
            cls_idx = names.index(cls)
            x, y, w, h = item.get("bbox", [0, 0, 1, 1])
            # bbox is [x,y,w,h] in normalized coords in our synthetic labels
            cx = x + w / 2
            cy = y + h / 2
            lines.append(f"{cls_idx} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
        (root / "labels" / split / f"{stem}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    data_yaml = root / "dataset.yaml"
    import yaml

    data_yaml.write_text(
        yaml.safe_dump(
            {
                "path": str(root.resolve()),
                "train": "images/train",
                "val": "images/val",
                "test": "images/test",
                "names": {i: n for i, n in enumerate(names)},
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    model = YOLO("yolov8n.pt")
    results = model.train(data=str(data_yaml), epochs=1, imgsz=64, project="runs/watchtower", name="lab03", exist_ok=True)
    save_dir = Path(getattr(results, "save_dir", "runs/watchtower/lab03"))
    weights = save_dir / "weights" / "best.pt"
    return {
        "type": "ultralytics-yolov8n",
        "name": settings.model_name,
        "version": settings.model_version,
        "dataset_version": settings.dataset_version,
        "classes": names,
        "weights_path": str(weights),
        "trained_at": _utc_now(),
        "backend": "ultralytics",
    }


def evaluate_model(settings: Settings, storage: Storage, model: dict[str, Any], splits: dict[str, Any], split: str = "test") -> dict[str, Any]:
    if model.get("backend") == "ultralytics":
        # Minimal placeholder for real ultralytics eval; real runs would call model.val().
        return {
            "split": split,
            "num_examples": 0,
            "accuracy": None,
            "macro_recall": None,
            "note": "Run ultralytics validation on a real image dataset/GPU.",
            "per_class": {},
            "per_camera": {},
            "per_day_night": {},
        }
    examples = _load_examples(settings, storage, split, splits)
    metrics = evaluate_baseline(model, examples)
    metrics["split"] = split
    return metrics


def save_model_local(model: dict[str, Any], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(model, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def load_model_local(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))
