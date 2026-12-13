from __future__ import annotations

from watchtower.splits import assign_split, build_splits


def test_split_assignment_is_deterministic(settings) -> None:
    a = assign_split("cam-lb-01", "clip-0001", "2026-03-02T07:14:00+00:00", settings)
    b = assign_split("cam-lb-01", "clip-0001", "2026-03-02T07:14:00+00:00", settings)
    assert a == b
    assert a in {"train", "val", "test"}


def test_build_splits_covers_all_clips(settings) -> None:
    clips = [
        {"clip_id": "clip-0001", "camera_id": "cam-lb-01", "captured_at": "2026-03-02T07:14:00+00:00"},
        {"clip_id": "clip-0002", "camera_id": "cam-lb-01", "captured_at": "2026-03-02T07:16:30+00:00"},
        {"clip_id": "clip-0003", "camera_id": "cam-ent-01", "captured_at": "2026-03-02T08:02:15+00:00"},
        {"clip_id": "clip-0004", "camera_id": "cam-ent-01", "captured_at": "2026-03-02T18:41:05+00:00"},
        {"clip_id": "clip-0005", "camera_id": "cam-park-01", "captured_at": "2026-03-02T23:07:45+00:00"},
    ]
    s = build_splits(clips, settings)
    assert s["num_clips"] == 5
    assert sum(s["counts"].values()) == 5
    assert all(v > 0 for v in s["counts"].values())
    assert s["content_hash"].startswith("sha256:")
    ids = [a["clip_id"] for a in s["assignments"]]
    assert len(ids) == len(set(ids))
