"""S3 adapter: buckets, byte round-trips, key listing.

Bytes in, bytes out. This module never interprets a payload, so the same code
serves clips in Lab 02 and model artefacts in Lab 03.
"""

from __future__ import annotations

from collections.abc import Iterable

import boto3
from botocore.exceptions import ClientError

from .config import Settings

_MISSING_BUCKET_CODES = {"404", "NoSuchBucket", "NotFound"}


class Storage:
    """Small, explicit wrapper around the S3 calls WatchTower needs."""

    def __init__(self, settings: Settings, client=None) -> None:
        self.settings = settings
        self._client = client

    @property
    def client(self):
        if self._client is None:
            self._client = boto3.client("s3", **self.settings.boto_kwargs())
        return self._client

    # -- buckets ---------------------------------------------------------

    def bucket_exists(self, name: str) -> bool:
        try:
            self.client.head_bucket(Bucket=name)
            return True
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in _MISSING_BUCKET_CODES:
                return False
            raise

    def ensure_buckets(self) -> list[str]:
        """Create missing buckets and return the names that were created."""
        created: list[str] = []
        for name in self.settings.buckets:
            if self.bucket_exists(name):
                continue
            self.client.create_bucket(Bucket=name)
            created.append(name)
        return created

    def missing_buckets(self) -> list[str]:
        return [name for name in self.settings.buckets if not self.bucket_exists(name)]

    # -- objects ---------------------------------------------------------

    def put_bytes(
        self,
        bucket: str,
        key: str,
        data: bytes,
        metadata: dict[str, str] | None = None,
    ) -> str:
        """Store *data* and return the ETag without quotes."""
        response = self.client.put_object(
            Bucket=bucket,
            Key=key,
            Body=data,
            Metadata=metadata or {},
        )
        return str(response.get("ETag", "")).strip('"')

    def get_bytes(self, bucket: str, key: str) -> bytes:
        response = self.client.get_object(Bucket=bucket, Key=key)
        return response["Body"].read()

    def delete(self, bucket: str, key: str) -> None:
        self.client.delete_object(Bucket=bucket, Key=key)

    def exists(self, bucket: str, key: str) -> bool:
        try:
            self.client.head_object(Bucket=bucket, Key=key)
            return True
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise

    def list_keys(self, bucket: str, prefix: str = "") -> list[str]:
        keys: list[str] = []
        paginator = self.client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
            keys.extend(item["Key"] for item in page.get("Contents", []))
        return keys

    def delete_many(self, bucket: str, keys: Iterable[str]) -> None:
        batch = [{"Key": key} for key in keys]
        for start in range(0, len(batch), 1000):
            self.client.delete_objects(
                Bucket=bucket,
                Delete={"Objects": batch[start : start + 1000], "Quiet": True},
            )
