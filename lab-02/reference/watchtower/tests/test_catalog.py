"""DynamoDB adapter behaviour: schema, validation, access patterns."""

from __future__ import annotations

import pytest

from watchtower import Catalog, Settings
from watchtower.catalog import EVENTS_INDEX

CAMERA = {
    "camera_id": "cam-lb-01",
    "site_id": "site-loading-bay",
    "name": "Loading bay north",
    "rtsp_url": "rtsp://10.20.0.11/stream1",
    "status": "active",
    "fps": 15,
}


def test_ensure_tables_is_idempotent(aws: Settings) -> None:
    catalog = Catalog(aws)

    first = catalog.ensure_tables()
    second = catalog.ensure_tables()

    assert first == [aws.cameras_table, aws.events_table]
    assert second == []
    assert catalog.events_gsi_name() == EVENTS_INDEX


def test_camera_roundtrip_preserves_types(aws: Settings) -> None:
    catalog = Catalog(aws)
    catalog.ensure_tables()
    catalog.put_camera(CAMERA)

    fetched = catalog.get_camera("cam-lb-01")

    assert fetched == CAMERA
    assert fetched is not None
    assert isinstance(fetched["fps"], int)
    assert catalog.count(aws.cameras_table) == 1
    assert [camera["camera_id"] for camera in catalog.list_cameras()] == ["cam-lb-01"]


def test_camera_validation_names_the_missing_field(aws: Settings) -> None:
    catalog = Catalog(aws)
    catalog.ensure_tables()
    broken = {key: value for key, value in CAMERA.items() if key != "rtsp_url"}

    with pytest.raises(ValueError, match="rtsp_url"):
        catalog.put_camera(broken)


def test_events_are_queried_newest_first(aws: Settings) -> None:
    catalog = Catalog(aws)
    catalog.ensure_tables()
    for index, captured_at in enumerate(
        ["2026-03-02T07:00:00+00:00", "2026-03-02T09:00:00+00:00", "2026-03-02T08:00:00+00:00"]
    ):
        catalog.put_event(
            {
                "event_id": f"evt-{index}",
                "camera_id": "cam-lb-01",
                "captured_at": captured_at,
                "label": "person",
                "confidence": 0.9,
            }
        )

    events = catalog.events_for_camera("cam-lb-01")

    assert [event["captured_at"] for event in events] == [
        "2026-03-02T09:00:00+00:00",
        "2026-03-02T08:00:00+00:00",
        "2026-03-02T07:00:00+00:00",
    ]
    assert events[0]["confidence"] == pytest.approx(0.9)


def test_event_rejects_unknown_label_shape(aws: Settings) -> None:
    catalog = Catalog(aws)
    catalog.ensure_tables()

    with pytest.raises(ValueError, match="captured_at"):
        catalog.put_event(
            {
                "event_id": "evt-bad",
                "camera_id": "cam-lb-01",
                "label": "person",
                "confidence": 0.5,
            }
        )
