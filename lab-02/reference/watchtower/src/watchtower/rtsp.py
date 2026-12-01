"""RTSP capture adapter for Lab 02 hybrid ingestion.

Captures short clips from RTSP sources using ffmpeg, writes clip metadata
to the raw bucket, and optionally keeps local clip files for debugging.
The downstream Lab 02 pipeline consumes the same raw clip metadata contract.
"""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import CLIP_PREFIX, Settings
from .storage import Storage


class RtspCaptureError(RuntimeError):
    pass


def parse_rtsp_sources(value: str) -> list[dict[str, str]]:
    """Parse `camera_id=rtsp://...` pairs from comma/semicolon/newline-separated string."""
    sources: list[dict[str, str]] = []
    if not value:
        return sources
    # Support comma, semicolon, or newline separators.
    normalized = value.replace(";", "\n").replace(",", "\n")
    for raw in normalized.splitlines():
        item = raw.strip()
        if not item or "=" not in item:
            continue
        camera_id, url = item.split("=", 1)
        camera_id = camera_id.strip()
        url = url.strip()
        if camera_id and url:
            sources.append({"camera_id": camera_id, "rtsp_url": url})
    return sources


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def clip_id_for(camera_id: str, captured_at: str, index: int) -> str:
    ts = captured_at.replace("-", "").replace(":", "").replace("+00:00", "Z")
    return f"{camera_id}-{ts}-{index:03d}"


def capture_clip(
    *,
    ffmpeg_bin: str,
    rtsp_url: str,
    output_path: Path,
    clip_seconds: int,
    transport: str = "tcp",
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-rtsp_transport",
        transport,
        "-i",
        rtsp_url,
        "-t",
        str(max(1, int(clip_seconds))),
        "-c",
        "copy",
        str(output_path),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except FileNotFoundError as exc:
        raise RtspCaptureError(
            f"ffmpeg binary not found: {ffmpeg_bin!r}. Install ffmpeg or set WT_FFMPEG_BIN."
        ) from exc
    if proc.returncode != 0:
        stderr = (proc.stderr or "").strip()
        stdout = (proc.stdout or "").strip()
        detail = stderr or stdout or f"exit {proc.returncode}"
        raise RtspCaptureError(f"ffmpeg capture failed for {rtsp_url}: {detail}")


def build_rtsp_clip_record(
    *,
    camera_id: str,
    clip_id: str,
    captured_at: str,
    rtsp_url: str,
    clip_seconds: int,
    local_path: str,
) -> dict[str, Any]:
    return {
        "clip_id": clip_id,
        "camera_id": camera_id,
        "captured_at": captured_at,
        "duration_seconds": max(1, int(clip_seconds)),
        "encoding": "h264",
        "source": "rtsp",
        "rtsp_url": rtsp_url,
        "local_path": local_path,
    }


def capture_rtsp_sources(settings: Settings, storage: Storage) -> list[dict[str, Any]]:
    sources = parse_rtsp_sources(settings.rtsp_sources)
    if not sources:
        raise RtspCaptureError(
            "No RTSP sources configured. Set WT_RTSP_SOURCES as 'camera_id=rtsp://...'."
        )

    output_dir = Path(settings.rtsp_output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    captured: list[dict[str, Any]] = []

    for idx, src in enumerate(sources, start=1):
        camera_id = src["camera_id"]
        rtsp_url = src["rtsp_url"]
        captured_at = utc_now_iso()
        clip_id = clip_id_for(camera_id, captured_at, idx)
        local_path = output_dir / camera_id / f"{clip_id}.mp4"
        capture_clip(
            ffmpeg_bin=settings.ffmpeg_bin,
            rtsp_url=rtsp_url,
            output_path=local_path,
            clip_seconds=settings.rtsp_clip_seconds,
            transport=settings.rtsp_transport,
        )
        record = build_rtsp_clip_record(
            camera_id=camera_id,
            clip_id=clip_id,
            captured_at=captured_at,
            rtsp_url=rtsp_url,
            clip_seconds=settings.rtsp_clip_seconds,
            local_path=str(local_path),
        )
        key = f"{CLIP_PREFIX}{camera_id}/{clip_id}.json"
        storage.put_bytes(
            settings.raw_bucket,
            key,
            json.dumps(record, indent=2, sort_keys=True).encode("utf-8"),
            metadata={"camera-id": camera_id, "source": "rtsp"},
        )
        captured.append({"key": key, **record})
    return captured
