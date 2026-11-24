#!/usr/bin/env python3
"""Acceptance checks for Lab 01. Exit 0 on success, 1 on any failure.

This is the artefact that replaces screenshots: it is code, it runs in CI from
Lab 05, and it fails loudly when the platform is incomplete.
"""

from __future__ import annotations

import json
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
    EventBus,
    Settings,
    Storage,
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
    clips = [
        key for key in storage.list_keys(settings.raw_bucket, CLIP_PREFIX) if key.endswith(".json")
    ]

    if len(cameras) != EXPECTED_CAMERAS:
        checks.fail("seed", f"{len(cameras)} cameras, expected {EXPECTED_CAMERAS}")
        return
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


def main() -> int:
    load_dotenv()
    settings = Settings.from_env()
    checks = Checks()
    storage = Storage(settings)
    catalog = Catalog(settings)
    bus = EventBus(settings)

    check_buckets(checks, storage, settings)
    check_tables(checks, catalog, settings)
    check_queue(checks, bus, settings)
    check_logs(checks, settings)
    check_s3_roundtrip(checks, storage, settings)
    check_sqs_roundtrip(checks, bus, settings)
    check_seed(checks, storage, catalog, settings)

    if checks.failures:
        print(f"FAIL lab-01 ({checks.failures} check(s) failed)")
        return 1
    print("PASS lab-01")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
