"""Shared fixtures: settings with test-only names, and mocked AWS."""

from __future__ import annotations

import pytest
from moto import mock_aws

from watchtower import Settings


@pytest.fixture
def settings() -> Settings:
    """A settings object that never points at the emulator or real AWS."""
    return Settings(
        endpoint_url=None,
        region="us-east-1",
        access_key_id="test",
        secret_access_key="test",
        raw_bucket="wt-test-raw",
        curated_bucket="wt-test-curated",
        models_bucket="wt-test-models",
        cameras_table="wt-test-cameras",
        events_table="wt-test-events",
        frame_queue="wt-test-frame-jobs",
        frame_dlq="wt-test-frame-dlq",
        log_group="/watchtower/test",
        skip_logs=True,
    )


@pytest.fixture
def aws(settings: Settings):
    """Patch boto3 with moto for the duration of one test."""
    with mock_aws():
        yield settings
