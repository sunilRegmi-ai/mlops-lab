"""Configuration for WatchTower.

This is the only module that reads the process environment. Every other module
receives a :class:`Settings` instance, so tests can build one without touching
``os.environ`` and production can be reached by deleting one line from ``.env``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

#: Prefix for clip metadata objects inside the raw bucket.
CLIP_PREFIX = "clips/"
#: Prefix for curated frames in the curated bucket.
FRAME_PREFIX = "frames/"
#: Prefix for curated labels in the curated bucket.
LABEL_PREFIX = "labels/"

_TRUTHY = {"1", "true", "yes", "on"}


def load_dotenv(path: str | os.PathLike[str] = ".env") -> None:
    """Load ``KEY=VALUE`` pairs from *path* without overwriting the environment.

    A deliberately small substitute for python-dotenv: comments, blank lines,
    optional surrounding quotes, no interpolation, no export keyword.
    """
    env_path = Path(path)
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key.startswith("export "):
            key = key[len("export ") :].strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


@dataclass(frozen=True)
class Settings:
    """Immutable view of one deployment target."""

    endpoint_url: str | None = "http://localhost:4566"
    region: str = "us-east-1"
    access_key_id: str = "test"
    secret_access_key: str = "test"

    raw_bucket: str = "wt-raw"
    curated_bucket: str = "wt-curated"
    models_bucket: str = "wt-models"

    cameras_table: str = "wt-cameras"
    events_table: str = "wt-events"

    frame_queue: str = "wt-frame-jobs"
    frame_dlq: str = "wt-frame-dlq"

    log_group: str = "/watchtower/lab1"
    skip_logs: bool = False

    # Lab 02: dataset factory
    dataset_version: str = "v1"
    curated_prefix: str = "datasets/"
    sample_frames_per_clip: int = 3
    label_schema_version: int = 1
    allowed_labels: tuple[str, ...] = ("person", "vehicle")

    # Lab 02: RTSP hybrid ingestion
    source_mode: str = "synthetic"
    rtsp_sources: str = ""
    rtsp_transport: str = "tcp"
    rtsp_clip_seconds: int = 5
    ffmpeg_bin: str = "ffmpeg"
    rtsp_output_dir: str = "data/raw/rtsp"

    # Lab 03: model development
    model_name: str = "watchtower-detector"
    model_version: str = "v1"
    train_backend: str = "baseline"  # baseline|ultralytics|auto
    split_seed: int = 42
    train_ratio: float = 0.6
    val_ratio: float = 0.2
    test_ratio: float = 0.2
    min_map50: float = 0.50
    min_slice_recall: float = 0.50
    mlflow_tracking_uri: str = "file:./mlruns"
    mlflow_experiment: str = "watchtower-lab03"

    # DVC remote (S3-compatible; defaults to Floci, can point to MinIO)
    dvc_remote_name: str = "storage"
    dvc_bucket: str = "wt-dvc"
    dvc_endpoint_url: str = "http://localhost:4566"
    dvc_access_key_id: str = "test"
    dvc_secret_access_key: str = "test"

    @classmethod
    def from_env(cls) -> Settings:
        """Build settings from the environment, applying lab defaults."""
        env = os.environ
        allowed = tuple(
            label.strip()
            for label in env.get("WT_ALLOWED_LABELS", "person,vehicle").split(",")
            if label.strip()
        )
        source_mode = (env.get("WT_SOURCE_MODE") or "synthetic").strip().lower()
        if source_mode not in ("synthetic", "rtsp"):
            source_mode = "synthetic"
        train_backend = (env.get("WT_TRAIN_BACKEND") or "baseline").strip().lower()
        if train_backend not in ("baseline", "ultralytics", "auto"):
            train_backend = "baseline"
        return cls(
            endpoint_url=env.get("AWS_ENDPOINT_URL") or None,
            region=env.get("AWS_DEFAULT_REGION") or env.get("AWS_REGION") or "us-east-1",
            access_key_id=env.get("AWS_ACCESS_KEY_ID", "test"),
            secret_access_key=env.get("AWS_SECRET_ACCESS_KEY", "test"),
            raw_bucket=env.get("WT_RAW_BUCKET", "wt-raw"),
            curated_bucket=env.get("WT_CURATED_BUCKET", "wt-curated"),
            models_bucket=env.get("WT_MODELS_BUCKET", "wt-models"),
            cameras_table=env.get("WT_CAMERAS_TABLE", "wt-cameras"),
            events_table=env.get("WT_EVENTS_TABLE", "wt-events"),
            frame_queue=env.get("WT_FRAME_QUEUE", "wt-frame-jobs"),
            frame_dlq=env.get("WT_FRAME_DLQ", "wt-frame-dlq"),
            log_group=env.get("WT_LOG_GROUP", "/watchtower/lab1"),
            skip_logs=env.get("WT_SKIP_LOGS", "0").lower() in _TRUTHY,
            dataset_version=env.get("WT_DATASET_VERSION", "v1"),
            curated_prefix=env.get("WT_CURATED_PREFIX", "datasets/"),
            sample_frames_per_clip=int(env.get("WT_SAMPLE_FRAMES_PER_CLIP", "3")),
            label_schema_version=int(env.get("WT_LABEL_SCHEMA_VERSION", "1")),
            allowed_labels=allowed or ("person", "vehicle"),
            source_mode=source_mode,
            rtsp_sources=env.get("WT_RTSP_SOURCES", ""),
            rtsp_transport=(env.get("WT_RTSP_TRANSPORT") or "tcp").strip().lower(),
            rtsp_clip_seconds=int(env.get("WT_RTSP_CLIP_SECONDS", "5")),
            ffmpeg_bin=env.get("WT_FFMPEG_BIN", "ffmpeg"),
            rtsp_output_dir=env.get("WT_RTSP_OUTPUT_DIR", "data/raw/rtsp"),
            model_name=env.get("WT_MODEL_NAME", "watchtower-detector"),
            model_version=env.get("WT_MODEL_VERSION", "v1"),
            train_backend=train_backend,
            split_seed=int(env.get("WT_SPLIT_SEED", "42")),
            train_ratio=float(env.get("WT_TRAIN_RATIO", "0.6")),
            val_ratio=float(env.get("WT_VAL_RATIO", "0.2")),
            test_ratio=float(env.get("WT_TEST_RATIO", "0.2")),
            min_map50=float(env.get("WT_MIN_MAP50", "0.50")),
            min_slice_recall=float(env.get("WT_MIN_SLICE_RECALL", "0.50")),
            mlflow_tracking_uri=env.get("MLFLOW_TRACKING_URI", "file:./mlruns"),
            mlflow_experiment=env.get("WT_MLFLOW_EXPERIMENT", "watchtower-lab03"),
            dvc_remote_name=env.get("DVC_REMOTE_NAME", "storage"),
            dvc_bucket=env.get("WT_DVC_BUCKET", "wt-dvc"),
            dvc_endpoint_url=env.get("DVC_ENDPOINT_URL", env.get("AWS_ENDPOINT_URL", "http://localhost:4566")),
            dvc_access_key_id=env.get("DVC_ACCESS_KEY_ID", env.get("AWS_ACCESS_KEY_ID", "test")),
            dvc_secret_access_key=env.get("DVC_SECRET_ACCESS_KEY", env.get("AWS_SECRET_ACCESS_KEY", "test")),
        )

    @property
    def buckets(self) -> tuple[str, str, str]:
        return (self.raw_bucket, self.curated_bucket, self.models_bucket)

    @property
    def tables(self) -> tuple[str, str]:
        return (self.cameras_table, self.events_table)

    @property
    def manifest_key(self) -> str:
        prefix = self.curated_prefix.rstrip("/")
        return f"{prefix}/{self.dataset_version}/manifest.json"

    @property
    def quality_report_key(self) -> str:
        prefix = self.curated_prefix.rstrip("/")
        return f"{prefix}/{self.dataset_version}/quality-report.json"

    @property
    def splits_key(self) -> str:
        prefix = self.curated_prefix.rstrip("/")
        return f"{prefix}/{self.dataset_version}/splits.json"

    @property
    def model_prefix(self) -> str:
        return f"{self.model_name}/{self.model_version}"

    @property
    def model_artifact_key(self) -> str:
        return f"{self.model_prefix}/model.json"

    @property
    def model_card_key(self) -> str:
        return f"{self.model_prefix}/model-card.json"

    @property
    def model_metrics_key(self) -> str:
        return f"{self.model_prefix}/metrics.json"

    @property
    def registry_key(self) -> str:
        return f"registry/{self.model_name}.json"

    def boto_kwargs(self) -> dict[str, str]:
        """Keyword arguments shared by every boto3 client."""
        kwargs = {
            "region_name": self.region,
            "aws_access_key_id": self.access_key_id,
            "aws_secret_access_key": self.secret_access_key,
        }
        if self.endpoint_url:
            kwargs["endpoint_url"] = self.endpoint_url
        return kwargs

    def dvc_remote_env(self) -> dict[str, str]:
        """Environment variables for DVC S3 remote access."""
        return {
            "AWS_ACCESS_KEY_ID": self.dvc_access_key_id,
            "AWS_SECRET_ACCESS_KEY": self.dvc_secret_access_key,
            "AWS_DEFAULT_REGION": self.region,
        }
