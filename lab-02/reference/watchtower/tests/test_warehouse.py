"""DuckDB warehouse (ELT) tests: load curated facts, transform with SQL, stay idempotent."""

from __future__ import annotations

from watchtower import (
    DatasetStore,
    Settings,
    Storage,
    build_manifest,
    build_warehouse,
    sample_all_clips,
)


def _seed_curated(settings: Settings, storage: Storage) -> dict:
    clips = [
        {
            "clip_id": "clip-0001",
            "camera_id": "cam-lb-01",
            "captured_at": "2026-03-02T07:14:00+00:00",
        },
        {
            "clip_id": "clip-0002",
            "camera_id": "cam-lb-01",
            "captured_at": "2026-03-02T07:16:30+00:00",
        },
    ]
    result = sample_all_clips(clips, settings, storage)
    manifest = build_manifest(
        settings,
        frame_keys=result["frame_keys"],
        label_keys=result["label_keys"],
        camera_ids=result["camera_ids"],
        clip_count=result["clip_count"],
    )
    DatasetStore(settings, storage).put_manifest(manifest)
    return manifest


def test_warehouse_rows_match_curated_manifest(aws: Settings, tmp_path) -> None:
    storage = Storage(aws)
    storage.ensure_buckets()
    manifest = _seed_curated(aws, storage)

    summary = build_warehouse(aws, storage, db_path=tmp_path / "watchtower.duckdb")

    assert summary["tables"]["frames"] == manifest["num_frames"]
    assert summary["tables"]["dataset_manifests"] == 1
    assert summary["consistent"] is True
    assert sum(row["frames"] for row in summary["by_class"]) == manifest["num_frames"]
    assert len(summary["frames_per_clip"]) == 2
    assert {row["camera_id"] for row in summary["by_camera_class"]} == {"cam-lb-01"}
    assert {row["label_source"] for row in summary["label_source_mix"]} == {"synthetic"}


def test_warehouse_rebuild_is_idempotent(aws: Settings, tmp_path) -> None:
    storage = Storage(aws)
    storage.ensure_buckets()
    manifest = _seed_curated(aws, storage)
    db_path = tmp_path / "watchtower.duckdb"

    first = build_warehouse(aws, storage, db_path=db_path)
    second = build_warehouse(aws, storage, db_path=db_path)

    assert first["tables"] == second["tables"]
    assert second["tables"]["frames"] == manifest["num_frames"]
    assert second["tables"]["dataset_manifests"] == 1
    assert second["by_class"] == first["by_class"]


def test_warehouse_flags_manifest_mismatch(aws: Settings, tmp_path) -> None:
    storage = Storage(aws)
    storage.ensure_buckets()
    manifest = _seed_curated(aws, storage)

    labels = sorted(storage.list_keys(aws.curated_bucket, "labels/"))
    storage.delete(aws.curated_bucket, labels[0])

    summary = build_warehouse(aws, storage, db_path=tmp_path / "watchtower.duckdb")

    assert summary["consistent"] is False
    assert summary["manifest_vs_facts"]["manifest_frames"] == manifest["num_frames"]
    assert summary["manifest_vs_facts"]["warehouse_frames"] == manifest["num_frames"] - 1
