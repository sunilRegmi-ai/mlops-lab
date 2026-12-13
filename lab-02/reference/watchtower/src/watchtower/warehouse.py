"""Local analytical warehouse (DuckDB) for Lab 02.

This is the *ELT* half of the pipeline. ``make ingest`` already extracts and
transforms raw clips into curated JSON/objects (the ETL-style path). This
module loads those curated facts into a small warehouse and transforms them
with SQL views, so the analytical questions (class mix, frames per camera,
manifest-vs-facts consistency) are answered by the warehouse instead of by
Python loops.

The S3 zones remain the lake of record; the DuckDB file is a disposable
projection that can be rebuilt from ``wt-curated`` at any time.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import Settings
from .dataset import DatasetStore
from .storage import Storage

FRAMES_TABLE = "frames"
MANIFESTS_TABLE = "dataset_manifests"
QUALITY_TABLE = "quality_reports"

_SCHEMA = {
    FRAMES_TABLE: """
        CREATE OR REPLACE TABLE frames (
            label_key     VARCHAR,
            frame_key     VARCHAR,
            camera_id     VARCHAR,
            clip_id       VARCHAR,
            frame_index   INTEGER,
            captured_at   TIMESTAMP,
            label_class   VARCHAR,
            label_source  VARCHAR
        )
    """,
    MANIFESTS_TABLE: """
        CREATE OR REPLACE TABLE dataset_manifests (
            dataset_version VARCHAR,
            created_at      TIMESTAMP,
            num_clips       INTEGER,
            num_frames      INTEGER,
            num_labels      INTEGER,
            label_classes   VARCHAR,
            source          VARCHAR
        )
    """,
    QUALITY_TABLE: """
        CREATE OR REPLACE TABLE quality_reports (
            dataset_version   VARCHAR,
            status            VARCHAR,
            num_frames        INTEGER,
            num_label_records INTEGER,
            error_count       INTEGER,
            warning_count     INTEGER
        )
    """,
}

_VIEWS = {
    "v_labels_per_camera_class": """
        SELECT camera_id, label_class, count(*) AS frames
        FROM frames
        GROUP BY camera_id, label_class
        ORDER BY camera_id, label_class
    """,
    "v_class_share": """
        SELECT
            label_class,
            count(*) AS frames,
            round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS pct
        FROM frames
        GROUP BY label_class
        ORDER BY pct DESC, label_class
    """,
    "v_frames_per_clip": """
        SELECT camera_id, clip_id, count(*) AS frames
        FROM frames
        GROUP BY camera_id, clip_id
        ORDER BY camera_id, clip_id
    """,
    "v_label_source_mix": """
        SELECT label_source, count(*) AS frames
        FROM frames
        GROUP BY label_source
        ORDER BY label_source
    """,
    "v_manifest_vs_facts": """
        SELECT
            (SELECT num_frames FROM dataset_manifests) AS manifest_frames,
            (SELECT count(*) FROM frames)               AS warehouse_frames,
            (SELECT num_labels FROM dataset_manifests)  AS manifest_labels,
            (SELECT count(*) FROM frames)               AS warehouse_labels
    """,
}


def _connect(db_path: str | Path):
    import duckdb  # imported lazily so the rest of the package stays light

    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(path))


def _label_rows(settings: Settings, storage: Storage) -> list[dict[str, Any]]:
    """One row per label record; this is the 'L' in ELT (no transformation yet)."""
    store = DatasetStore(settings, storage)
    rows: list[dict[str, Any]] = []
    for key in store.list_label_keys():
        payload = json.loads(storage.get_bytes(settings.curated_bucket, key).decode("utf-8"))
        labels = payload.get("labels") or []
        for item in labels:
            rows.append(
                {
                    "label_key": key,
                    "frame_key": payload.get("frame_key"),
                    "camera_id": payload.get("camera_id"),
                    "clip_id": payload.get("clip_id"),
                    "frame_index": payload.get("frame_index"),
                    "captured_at": payload.get("captured_at"),
                    "label_class": item.get("class") if isinstance(item, dict) else None,
                    "label_source": payload.get("label_source"),
                }
            )
    return rows


def _rows(conn, sql: str) -> list[dict[str, Any]]:
    cursor = conn.execute(sql)
    columns = [description[0] for description in cursor.description]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def build_warehouse(
    settings: Settings,
    storage: Storage | None = None,
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    """(Re)build the DuckDB warehouse from curated objects. Idempotent by design."""
    storage = storage or Storage(settings)
    store = DatasetStore(settings, storage)
    path = Path(db_path or settings.warehouse_path)

    manifest = store.get_manifest()
    report = store.get_quality_report()
    facts = _label_rows(settings, storage)

    conn = _connect(path)
    try:
        for statement in _SCHEMA.values():
            conn.execute(statement)

        if facts:
            conn.executemany(
                """
                INSERT INTO frames VALUES (?, ?, ?, ?, ?, CAST(? AS TIMESTAMP), ?, ?)
                """,
                [
                    (
                        row["label_key"],
                        row["frame_key"],
                        row["camera_id"],
                        row["clip_id"],
                        row["frame_index"],
                        row["captured_at"],
                        row["label_class"],
                        row["label_source"],
                    )
                    for row in facts
                ],
            )

        if manifest:
            conn.execute(
                """
                INSERT INTO dataset_manifests VALUES (?, CAST(? AS TIMESTAMP), ?, ?, ?, ?, ?)
                """,
                [
                    manifest.get("dataset_version"),
                    manifest.get("created_at"),
                    manifest.get("num_clips"),
                    manifest.get("num_frames"),
                    manifest.get("num_labels"),
                    ",".join(manifest.get("label_classes") or []),
                    (manifest.get("provenance") or {}).get("source"),
                ],
            )

        if report:
            conn.execute(
                "INSERT INTO quality_reports VALUES (?, ?, ?, ?, ?, ?)",
                [
                    report.get("dataset_version"),
                    report.get("status"),
                    report.get("num_frames"),
                    report.get("num_label_records"),
                    len(report.get("errors") or []),
                    len(report.get("warnings") or []),
                ],
            )

        for name, query in _VIEWS.items():
            conn.execute(f"CREATE OR REPLACE VIEW {name} AS {query}")

        consistency = _rows(conn, "SELECT * FROM v_manifest_vs_facts")[0]
        summary = {
            "db_path": str(path),
            "tables": {
                name: _rows(conn, f"SELECT count(*) AS n FROM {name}")[0]["n"]
                for name in (FRAMES_TABLE, MANIFESTS_TABLE, QUALITY_TABLE)
            },
            "by_class": _rows(conn, "SELECT * FROM v_class_share"),
            "by_camera_class": _rows(conn, "SELECT * FROM v_labels_per_camera_class"),
            "frames_per_clip": _rows(conn, "SELECT * FROM v_frames_per_clip"),
            "label_source_mix": _rows(conn, "SELECT * FROM v_label_source_mix"),
            "manifest_vs_facts": consistency,
            "consistent": bool(
                consistency["manifest_frames"] == consistency["warehouse_frames"]
                and consistency["manifest_labels"] == consistency["warehouse_labels"]
            ),
        }
    finally:
        conn.close()
    return summary
