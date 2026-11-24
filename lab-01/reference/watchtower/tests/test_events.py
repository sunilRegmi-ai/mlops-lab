"""SQS adapter behaviour: redrive configuration and message lifecycle."""

from __future__ import annotations

import json

from watchtower import EventBus, Settings


def test_ensure_queues_is_idempotent(aws: Settings) -> None:
    bus = EventBus(aws)

    first = bus.ensure_queues()
    second = bus.ensure_queues()

    assert first == second
    assert bus.queue_url(aws.frame_queue) == first["queue"]


def test_main_queue_redrives_to_dlq(aws: Settings) -> None:
    bus = EventBus(aws)
    urls = bus.ensure_queues()

    policy = bus.redrive_policy(urls["queue"])

    assert policy["deadLetterTargetArn"].endswith(f":{aws.frame_dlq}")
    assert str(policy["maxReceiveCount"]) == "5"


def test_send_receive_delete_leaves_queue_empty(aws: Settings) -> None:
    bus = EventBus(aws)
    bus.ensure_queues()
    payload = {"camera_id": "cam-lb-01", "clip_id": "clip-0001"}

    message_id = bus.send(payload)
    received = bus.receive(max_messages=1)

    assert message_id
    assert len(received) == 1
    assert json.loads(received[0]["body"]) == payload

    bus.delete(received[0]["receipt_handle"])
    assert bus.depth() == 0


def test_drain_removes_everything(aws: Settings) -> None:
    bus = EventBus(aws)
    bus.ensure_queues()
    for sequence in range(3):
        bus.send({"sequence": sequence})

    assert bus.drain() == 3
    assert bus.depth() == 0


def test_require_url_is_actionable(aws: Settings) -> None:
    bus = EventBus(aws)

    try:
        bus.send({"camera_id": "cam-lb-01"})
    except RuntimeError as exc:
        assert "make bootstrap" in str(exc)
    else:  # pragma: no cover - the assertion above is the real check
        raise AssertionError("send() should fail when the queue does not exist")
