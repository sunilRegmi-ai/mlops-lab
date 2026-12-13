#!/usr/bin/env python3
"""Acceptance checks for Lab 01 + Lab 02 + Lab 03. Exit 0 on success, 1 on any failure."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from watchtower import (  # noqa: E402
    CLIP_PREFIX,
    Catalog,
    DatasetStore,
    EventBus,
    ModelRegistry,
    Settings,
    SplitStore,
    Storage,
    build_quality_report,
    load_dotenv,
)
from watchtower.catalog import EVENTS_INDEX  # noqa: E402

ROUNDTRIP_PAYLOAD = b"watchtower-roundtrip!\n"  # exactly 22 bytes
ROUNDTRIP_KEY = "health/verify-roundtrip.bin"
EXPECTED_CAMERAS = 3
EXPECTED_CLIPS = 5


class Checks:
    def __init__(self) -> None:
        self.failures = 0

    def ok(self, label: str, detail: str) -> None:
        print(f"[ok] {label:<9}{detail}")

    def fail(self, label: str, detail: str) -> None:
        self.failures += 1
        print(f"[fail] {label:<9}{detail}")

    def skip(self, label: str, detail: str) -> None:
        print(f"[skip] {label:<9}{detail}")


# ---------- Lab 01 checks ----------

def check_buckets(checks: Checks, storage: Storage, settings: Settings) -> None:
    missing = storage.missing_buckets()
    if missing:
        checks.fail("buckets", f"missing {', '.join(missing)}")
    else:
        checks.ok("buckets", " ".join(settings.buckets))


def check_tables(checks: Checks, catalog: Catalog, settings: Settings) -> None:
    missing = [name for name in settings.tables if not catalog.table_exists(name)]
    if missing:
        checks.fail("tables", f"missing {', '.join(missing)}")
        return
    gsi = catalog.events_gsi_name()
    if gsi != EVENTS_INDEX:
        checks.fail("tables", f"{' '.join(settings.tables)} but no {EVENTS_INDEX}")
        return
    checks.ok("tables", f"{' '.join(settings.tables)} (+ camera-time gsi)")


def check_queue(checks: Checks, bus: EventBus, settings: Settings) -> None:
    queue_url = bus.queue_url(settings.frame_queue)
    dlq_url = bus.queue_url(settings.frame_dlq)
    if not queue_url:
        checks.fail("queue", f"{settings.frame_queue} missing")
        return
    if not dlq_url:
        checks.fail("queue", f"{settings.frame_dlq} missing")
        return
    policy = bus.redrive_policy(queue_url)
    target = str(policy.get("deadLetterTargetArn", ""))
    max_receive = policy.get("maxReceiveCount")
    if not target.endswith(f":{settings.frame_dlq}"):
        checks.fail("queue", f"redrive target is {target or 'unset'}")
        return
    if str(max_receive) != "5":
        checks.fail("queue", f"maxReceiveCount is {max_receive!r}, expected 5")
        return
    checks.ok("queue", f"{settings.frame_queue} (+ dlq, maxReceiveCount 5)")


def check_logs(checks: Checks, settings: Settings) -> None:
    if settings.skip_logs:
        checks.skip("logs", f"{settings.log_group} (WT_SKIP_LOGS=1)")
        return
    client = boto3.client("logs", **settings.boto_kwargs())
    try:
        response = client.describe_log_groups(logGroupNamePrefix=settings.log_group)
    except (ClientError, BotoCoreError) as exc:
        checks.fail("logs", f"{settings.log_group}: {exc}")
        return
    names = {group["logGroupName"] for group in response.get("logGroups", [])}
    if settings.log_group in names:
        checks.ok("logs", settings.log_group)
    else:
        checks.fail("logs", f"{settings.log_group} missing (or set WT_SKIP_LOGS=1)")


def check_s3_roundtrip(checks: Checks, storage: Storage, settings: Settings) -> None:
    if settings.raw_bucket in storage.missing_buckets():
        checks.fail("s3", f"bucket {settings.raw_bucket} missing")
        return
    try:
        storage.put_bytes(settings.raw_bucket, ROUNDTRIP_KEY, ROUNDTRIP_PAYLOAD)
        received = storage.get_bytes(settings.raw_bucket, ROUNDTRIP_KEY)
        if received != ROUNDTRIP_PAYLOAD:
            checks.fail("s3", f"payload changed: {len(received)} bytes")
            return
        checks.ok("s3", f"round-trip {len(received)} bytes")
    except (ClientError, BotoCoreError) as exc:
        checks.fail("s3", f"{type(exc).__name__}: {exc}")
    finally:
        try:
            storage.delete(settings.raw_bucket, ROUNDTRIP_KEY)
        except (ClientError, BotoCoreError):
            pass


def check_sqs_roundtrip(checks: Checks, bus: EventBus, settings: Settings) -> None:
    if not bus.queue_url(settings.frame_queue):
        checks.fail("sqs", f"queue {settings.frame_queue} missing")
        return
    try:
        bus.drain()
        payload = {"kind": "verify", "camera_id": "cam-lb-01", "sequence": 0}
        bus.send(payload)
        messages = bus.receive(max_messages=1, wait_seconds=1)
        if len(messages) != 1:
            checks.fail("sqs", f"expected 1 message, received {len(messages)}")
            return
        if json.loads(messages[0]["body"]) != payload:
            checks.fail("sqs", "message body changed in flight")
            return
        bus.delete(messages[0]["receipt_handle"])
        for _ in range(5):
            if bus.depth() == 0:
                break
            time.sleep(0.2)
        if bus.depth() != 0:
            checks.fail("sqs", f"queue depth is {bus.depth()} after delete")
            return
        checks.ok("sqs", "round-trip 1 message")
    except (ClientError, BotoCoreError) as exc:
        checks.fail("sqs", f"{type(exc).__name__}: {exc}")


def check_seed(checks: Checks, storage: Storage, catalog: Catalog, settings: Settings) -> None:
    if settings.raw_bucket in storage.missing_buckets():
        checks.fail("seed", f"bucket {settings.raw_bucket} missing")
        return
    if not catalog.table_exists(settings.cameras_table):
        checks.fail("seed", f"table {settings.cameras_table} missing")
        return

    cameras = catalog.list_cameras()
    clips = [key for key in storage.list_keys(settings.raw_bucket, CLIP_PREFIX) if key.endswith(".json")]
    if len(cameras) != EXPECTED_CAMERAS:
        checks.fail("seed", f"{len(cameras)} cameras, expected {EXPECTED_CAMERAS}")
        return
    expected_clips = 1 if settings.source_mode == "rtsp" else EXPECTED_CLIPS
    if settings.source_mode == "rtsp":
        if len(clips) < expected_clips:
            checks.fail("seed", f"{len(clips)} clips, expected >= {expected_clips} RTSP clips")
            return
    else:
        if len(clips) != EXPECTED_CLIPS:
            checks.fail("seed", f"{len(clips)} clips, expected {EXPECTED_CLIPS}")
            return
    camera_ids = {camera["camera_id"] for camera in cameras}
    for key in clips:
        try:
            clip = json.loads(storage.get_bytes(settings.raw_bucket, key))
            captured = datetime.fromisoformat(clip["captured_at"])
        except (ClientError, KeyError, ValueError) as exc:
            checks.fail("seed", f"{key} is not a valid clip record: {exc}")
            return
        if captured.tzinfo is None:
            checks.fail("seed", f"{key} lost its UTC offset")
            return
        if clip.get("camera_id") not in camera_ids:
            checks.fail("seed", f"{key} references unknown camera")
            return
    checks.ok("seed", f"{len(cameras)} cameras, {len(clips)} clips")


# ---------- Lab 02 checks ----------

def check_dataset_manifest(checks: Checks, store: DatasetStore, settings: Settings) -> dict | None:
    manifest = store.get_manifest()
    if manifest is None:
        checks.fail("lab02", f"manifest missing: s3://{settings.curated_bucket}/{settings.manifest_key}")
        return None
    required = ["dataset_version", "created_at", "num_clips", "num_frames", "num_labels", "provenance"]
    missing = [f for f in required if f not in manifest]
    if missing:
        checks.fail("lab02", f"manifest missing fields: {missing}")
        return None
    if manifest.get("dataset_version") != settings.dataset_version:
        checks.fail("lab02", f"manifest version {manifest.get('dataset_version')!r}")
        return None
    checks.ok("lab02", f"manifest v={manifest['dataset_version']} frames={manifest.get('num_frames')} labels={manifest.get('num_labels')}")
    return manifest


def check_curated_objects(checks: Checks, store: DatasetStore, manifest: dict | None) -> None:
    frames = store.list_frame_keys()
    labels = store.list_label_keys()
    if not frames:
        checks.fail("lab02", "no curated frames found")
        return
    if not labels:
        checks.fail("lab02", "no curated labels found")
        return
    if manifest:
        if len(frames) != manifest.get("num_frames"):
            checks.fail("lab02", f"frame count {len(frames)} != manifest {manifest.get('num_frames')}")
            return
        if len(labels) != manifest.get("num_labels"):
            checks.fail("lab02", f"label count {len(labels)} != manifest {manifest.get('num_labels')}")
            return
    checks.ok("lab02", f"curated objects {len(frames)} frames, {len(labels)} labels")


def check_quality_report(checks: Checks, settings: Settings, storage: Storage) -> None:
    report = build_quality_report(settings, storage)
    status = report.get("status")
    errors = report.get("errors", [])
    warnings = report.get("warnings", [])
    if status != "pass":
        checks.fail("lab02", f"quality report failed: {errors[:2]}")
        return
    checks.ok("lab02", f"quality report passed ({len(warnings)} warnings)")



# ---------- Lab 03/04 checks ----------

def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, text=True, capture_output=True)


def check_splits(checks: Checks, settings: Settings, storage: Storage) -> dict | None:
    store = SplitStore(settings, storage)
    splits = store.get()
    if splits is None:
        checks.fail("lab03", f"splits missing: s3://{settings.curated_bucket}/{settings.splits_key}")
        return None
    checks.ok("lab03", f"splits hash={str(splits.get('content_hash'))[:18]}...")
    return splits


def check_registry(checks: Checks, settings: Settings, storage: Storage):
    registry = ModelRegistry(settings, storage)
    prod = registry.get_alias("production")
    if not prod:
        checks.fail("lab04", "registry has no production alias")
        return None
    checks.ok("lab04", f"production -> {prod.get('version')}")
    return prod


def check_model_pull(checks: Checks, settings: Settings, storage: Storage, prod: dict | None) -> None:
    if not prod:
        return
    model_path = Path("models") / f"{settings.model_name}-{prod['version']}" / "model.json"
    if not model_path.exists():
        # download from S3
        model_path.parent.mkdir(parents=True, exist_ok=True)
        model_bytes = storage.get_bytes(settings.models_bucket, str(prod["artifact_key"]))
        model_path.write_bytes(model_bytes)
    import hashlib
    actual = "sha256:" + hashlib.sha256(model_path.read_bytes()).hexdigest()
    if actual != prod.get("model_hash"):
        checks.fail("lab04", f"model hash mismatch: {actual}")
        return
    checks.ok("lab04", f"model hash verified {actual[:18]}...")


def check_prediction(checks: Checks, settings: Settings, storage: Storage) -> None:
    from watchtower import DatasetStore, load_promoted_model, predict_from_s3
    store = DatasetStore(settings, storage)
    frames = store.list_frame_keys()
    if not frames:
        checks.fail("lab04", "no curated frames for prediction check")
        return
    model, _ = load_promoted_model(settings, storage)
    pred = predict_from_s3(model, settings, frames[0], storage)
    if "class" not in pred or pred.get("frame_key") != frames[0]:
        checks.fail("lab04", f"unexpected prediction payload: {pred}")
        return
    checks.ok("lab04", f"prediction class={pred.get('class')} frame={Path(frames[0]).name}")


def check_benchmark_evidence(checks: Checks) -> None:
    p = Path("evidence/benchmark.json")
    if not p.exists():
        checks.fail("lab04", "benchmark evidence missing (run make benchmark)")
        return
    report = json.loads(p.read_text(encoding="utf-8"))
    p95 = ((report.get("latency_ms") or {}).get("p95"))
    if p95 is None:
        checks.fail("lab04", "benchmark missing p95 latency")
        return
    checks.ok("lab04", f"benchmark p95_ms={p95} rps={report.get('throughput_rps')}")


def main() -> int:
    load_dotenv()
    settings = Settings.from_env()
    checks = Checks()
    storage = Storage(settings)
    catalog = Catalog(settings)
    bus = EventBus(settings)
    store = DatasetStore(settings, storage)

    # Lab 01
    check_buckets(checks, storage, settings)
    check_tables(checks, catalog, settings)
    check_queue(checks, bus, settings)
    check_logs(checks, settings)
    check_s3_roundtrip(checks, storage, settings)
    check_sqs_roundtrip(checks, bus, settings)
    check_seed(checks, storage, catalog, settings)

    # Lab 02
    manifest = check_dataset_manifest(checks, store, settings)
    check_curated_objects(checks, store, manifest)
    check_quality_report(checks, settings, storage)

    # Lab 03/04
    check_splits(checks, settings, storage)
    prod = check_registry(checks, settings, storage)
    check_model_pull(checks, settings, storage, prod)
    check_prediction(checks, settings, storage)
    check_benchmark_evidence(checks)

    if checks.failures:
        print(f"FAIL lab-04 ({checks.failures} check(s) failed)")
        return 1
    print("PASS lab-04")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
