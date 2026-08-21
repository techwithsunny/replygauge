"""Stream encrypted database archives to and from private S3-compatible storage."""

from __future__ import annotations

import os
import sys
from datetime import UTC, datetime, timedelta

from minio import Minio
from minio.sse import SseS3

PREFIX = "database/"
RETENTION = timedelta(days=7)


def required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def client() -> tuple[Minio, str]:
    bucket = required("RESOLVELAB_BACKUP_S3_BUCKET")
    secure_value = required("RESOLVELAB_BACKUP_S3_SECURE").lower()
    if secure_value not in {"true", "false"}:
        raise RuntimeError("RESOLVELAB_BACKUP_S3_SECURE must be true or false")
    return (
        Minio(
            required("RESOLVELAB_BACKUP_S3_HOST"),
            access_key=required("RESOLVELAB_BACKUP_S3_ACCESS_KEY"),
            secret_key=required("RESOLVELAB_BACKUP_S3_SECRET_KEY"),
            region=required("RESOLVELAB_BACKUP_S3_REGION"),
            secure=secure_value == "true",
        ),
        bucket,
    )


def validate_key(key: str) -> str:
    if not key.startswith(PREFIX) or ".." in key or not key.endswith(".tar.gz"):
        raise RuntimeError("Backup key must match database/<opaque timestamp>.tar.gz")
    return key


def upload(key: str) -> None:
    storage, bucket = client()
    sse_value = required("RESOLVELAB_BACKUP_S3_SERVER_SIDE_ENCRYPTION").lower()
    if sse_value not in {"true", "false"}:
        raise RuntimeError("RESOLVELAB_BACKUP_S3_SERVER_SIDE_ENCRYPTION must be true or false")
    storage.put_object(
        bucket,
        validate_key(key),
        sys.stdin.buffer,
        length=-1,
        part_size=10 * 1024 * 1024,
        content_type="application/gzip",
        metadata={"retention-days": "7"},
        sse=SseS3() if sse_value == "true" else None,
    )
    cutoff = datetime.now(UTC) - RETENTION
    for item in storage.list_objects(bucket, prefix=PREFIX, recursive=True):
        if item.last_modified is not None and item.last_modified < cutoff:
            storage.remove_object(bucket, item.object_name)


def download(key: str) -> None:
    storage, bucket = client()
    response = storage.get_object(bucket, validate_key(key))
    try:
        for chunk in response.stream(amt=1024 * 1024):
            sys.stdout.buffer.write(chunk)
    finally:
        response.close()
        response.release_conn()


if len(sys.argv) != 3 or sys.argv[1] not in {"upload", "download"}:
    raise SystemExit("usage: backup-transfer.py <upload|download> database/<timestamp>.tar.gz")

if sys.argv[1] == "upload":
    upload(sys.argv[2])
else:
    download(sys.argv[2])
