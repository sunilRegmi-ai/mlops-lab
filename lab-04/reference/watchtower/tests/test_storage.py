"""S3 adapter behaviour: idempotency, byte fidelity, prefix listing."""

from __future__ import annotations

from watchtower import Settings, Storage


def test_ensure_buckets_creates_once(aws: Settings) -> None:
    storage = Storage(aws)

    assert storage.ensure_buckets() == list(aws.buckets)
    assert storage.ensure_buckets() == []
    assert storage.missing_buckets() == []


def test_missing_bucket_is_reported_not_raised(aws: Settings) -> None:
    storage = Storage(aws)

    assert aws.raw_bucket in storage.missing_buckets()
    assert storage.bucket_exists(aws.raw_bucket) is False


def test_put_get_is_byte_exact(aws: Settings) -> None:
    storage = Storage(aws)
    storage.ensure_buckets()
    payload = bytes(range(256))

    etag = storage.put_bytes(aws.raw_bucket, "clips/a.bin", payload)

    assert etag
    assert storage.get_bytes(aws.raw_bucket, "clips/a.bin") == payload
    assert storage.exists(aws.raw_bucket, "clips/a.bin") is True


def test_list_keys_respects_prefix(aws: Settings) -> None:
    storage = Storage(aws)
    storage.ensure_buckets()
    storage.put_bytes(aws.raw_bucket, "clips/cam-1/a.json", b"{}")
    storage.put_bytes(aws.raw_bucket, "clips/cam-1/b.json", b"{}")
    storage.put_bytes(aws.raw_bucket, "clips/cam-2/c.json", b"{}")
    storage.put_bytes(aws.raw_bucket, "health/probe.bin", b"x")

    assert storage.list_keys(aws.raw_bucket, "clips/cam-1/") == [
        "clips/cam-1/a.json",
        "clips/cam-1/b.json",
    ]
    assert len(storage.list_keys(aws.raw_bucket, "clips/")) == 3


def test_delete_removes_object(aws: Settings) -> None:
    storage = Storage(aws)
    storage.ensure_buckets()
    storage.put_bytes(aws.raw_bucket, "health/probe.bin", b"x")

    storage.delete(aws.raw_bucket, "health/probe.bin")

    assert storage.exists(aws.raw_bucket, "health/probe.bin") is False
