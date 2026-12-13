"""WatchTower package.

The modules stay small on purpose: configuration, a storage adapter, a tiny
event-bus adapter, a camera catalogue adapter, and dataset/model helpers.
Scripts compose them; the business rules do not live in the Makefile.
"""

from .catalog import Catalog
from .config import CLIP_PREFIX, FRAME_PREFIX, LABEL_PREFIX, Settings, load_dotenv
from .dataset import DatasetStore, build_manifest
from .evaluation import build_evaluation_report, evaluate_gate
from .events import EventBus
from .ingestion import build_frame_job, enqueue_clip_jobs, list_raw_clips
from .registry import ModelRegistry
from .sampling import sample_all_clips, sample_clip
from .splits import SplitStore, build_splits, list_clips_from_raw
from .storage import Storage
from .training import evaluate_model, load_model_local, save_model_local, train_model
from .tracking import log_training_run
from .serving import load_local_model, load_promoted_model, predict_frame, predict_from_s3
from .validation import build_quality_report

__all__ = [
    "load_local_model",
    "load_promoted_model",
    "predict_frame",
    "predict_from_s3",
    "Catalog",
    "CLIP_PREFIX",
    "FRAME_PREFIX",
    "LABEL_PREFIX",
    "DatasetStore",
    "EventBus",
    "ModelRegistry",
    "Settings",
    "SplitStore",
    "Storage",
    "build_evaluation_report",
    "build_frame_job",
    "build_manifest",
    "build_quality_report",
    "build_splits",
    "enqueue_clip_jobs",
    "evaluate_gate",
    "evaluate_model",
    "list_clips_from_raw",
    "list_raw_clips",
    "load_dotenv",
    "load_model_local",
    "log_training_run",
    "sample_all_clips",
    "sample_clip",
    "save_model_local",
    "train_model",
]
