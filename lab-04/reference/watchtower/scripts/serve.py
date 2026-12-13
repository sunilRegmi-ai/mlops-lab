#!/usr/bin/env python3
"""Minimal WatchTower inference service for Lab 04 (stdlib HTTP)."""

from __future__ import annotations

import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from watchtower import Settings, Storage, load_dotenv, load_promoted_model, predict_from_s3  # noqa: E402

SETTINGS: Settings
STORAGE: Storage
MODEL: dict
ENTRY: dict
STATS = {"requests": 0, "predictions": 0, "errors": 0, "started_at": time.time()}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args) -> None:  # quieter
        return

    def do_GET(self) -> None:  # noqa: N802
        STATS["requests"] += 1
        if self.path == "/health":
            self._send(200, {"status": "ok", "model_version": MODEL.get("version"), "backend": MODEL.get("backend")})
            return
        if self.path == "/model":
            self._send(200, {"model": {k: v for k, v in MODEL.items() if k != "centroids"}, "registry": ENTRY})
            return
        if self.path == "/metrics":
            uptime = round(time.time() - STATS["started_at"], 3)
            self._send(200, {**STATS, "uptime_seconds": uptime})
            return
        self._send(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        STATS["requests"] += 1
        if self.path != "/predict":
            self._send(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length) or b"{}")
            frame_key = payload.get("frame_key")
            if not frame_key:
                STATS["errors"] += 1
                self._send(400, {"error": "frame_key required"})
                return
            t0 = time.perf_counter()
            pred = predict_from_s3(MODEL, SETTINGS, frame_key, STORAGE)
            latency_ms = round((time.perf_counter() - t0) * 1000, 3)
            pred["latency_ms"] = latency_ms
            STATS["predictions"] += 1
            self._send(200, pred)
        except Exception as exc:
            STATS["errors"] += 1
            self._send(500, {"error": str(exc)})


def main() -> int:
    global SETTINGS, STORAGE, MODEL, ENTRY
    load_dotenv()
    SETTINGS = Settings.from_env()
    STORAGE = Storage(SETTINGS)
    MODEL, ENTRY = load_promoted_model(SETTINGS, STORAGE)
    server = ThreadingHTTPServer((SETTINGS.serve_host, SETTINGS.serve_port), Handler)
    print(f"serving {MODEL.get('name')}:{MODEL.get('version')} on http://{SETTINGS.serve_host}:{SETTINGS.serve_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
