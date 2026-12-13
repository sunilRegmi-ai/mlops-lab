#!/usr/bin/env python3
"""Pull/verify the promoted model for Lab 04 using registry + DVC."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from watchtower import ModelRegistry, Settings, Storage, load_dotenv  # noqa: E402


def sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    load_dotenv()
    settings = Settings.from_env()
    storage = Storage(settings)
    registry = ModelRegistry(settings, storage)
    entry = registry.get_alias("production")
    if not entry:
        print("error: no production model in registry", file=sys.stderr)
        return 1

    # Try DVC pull for the model artifact if DVC is configured.
    model_path = Path("models") / f"{settings.model_name}-{entry['version']}" / "model.json"
    if not model_path.exists() and Path(".dvc").exists():
        print("model not local; attempting dvc pull...")
        subprocess.run(["dvc", "pull", "-r", settings.dvc_remote_name], check=False)

    # Fallback: download from S3 registry artifact.
    if not model_path.exists():
        model_path.parent.mkdir(parents=True, exist_ok=True)
        model_bytes = storage.get_bytes(settings.models_bucket, str(entry["artifact_key"]))
        model_path.write_bytes(model_bytes)
        print(f"downloaded model from s3://{settings.models_bucket}/{entry['artifact_key']}")

    actual = sha256(model_path)
    expected = entry.get("model_hash")
    if actual != expected:
        print(f"error: hash mismatch expected={expected} actual={actual}", file=sys.stderr)
        return 1

    evidence = {
        "production": entry,
        "model_path": str(model_path),
        "verified_hash": actual,
    }
    Path("evidence").mkdir(parents=True, exist_ok=True)
    Path("evidence/model-pull.json").write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"model verified: {entry['version']} {actual}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
