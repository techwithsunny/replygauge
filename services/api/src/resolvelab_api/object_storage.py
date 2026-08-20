"""Provider-neutral private object storage boundary for upload ingestion."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

from minio import Minio
from minio.datatypes import PostPolicy
from resolvelab_worker.telemetry import Telemetry, inert_telemetry

from .config import Settings


@dataclass(frozen=True, slots=True)
class SignedUploadForm:
    """Short-lived browser form without exposing storage credentials."""

    url: str
    fields: dict[str, str]
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class StoredObjectMetadata:
    """Observed storage properties used to reject declaration mismatches."""

    size_bytes: int
    content_type: str | None


class ObjectNotFound(Exception):
    """Raised when an opaque object key does not exist in private storage."""


class ObjectStore(Protocol):
    def create_upload_form(
        self,
        *,
        object_key: str,
        content_type: str,
        maximum_size_bytes: int,
        lifetime: timedelta,
    ) -> SignedUploadForm: ...

    def stat(self, object_key: str) -> StoredObjectMetadata: ...

    def read(self, object_key: str, *, maximum_size_bytes: int) -> bytes: ...

    def delete(self, object_key: str) -> None: ...


class MinioObjectStore:
    """MinIO/S3-compatible adapter; provider types do not leave this module."""

    def __init__(self, settings: Settings, *, telemetry: Telemetry | None = None) -> None:
        self._bucket = settings.s3_bucket
        self._secure = settings.s3_secure
        self._internal = Minio(
            f"{settings.s3_host}:{settings.s3_port}",
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
            secure=settings.s3_secure,
            region=settings.s3_region,
        )
        self._public = Minio(
            settings.s3_public_endpoint,
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
            secure=settings.s3_secure,
            region=settings.s3_region,
        )
        scheme = "https" if settings.s3_secure else "http"
        self._upload_url = f"{scheme}://{settings.s3_public_endpoint}/{self._bucket}"
        self._telemetry = telemetry or inert_telemetry("resolvelab-api")

    def create_upload_form(
        self,
        *,
        object_key: str,
        content_type: str,
        maximum_size_bytes: int,
        lifetime: timedelta,
    ) -> SignedUploadForm:
        with self._telemetry.measured_span(
            "storage.create_upload_form",
            {"storage.operation.name": "create_upload_form"},
            kind="storage",
        ):
            expires_at = datetime.now(UTC) + lifetime
            policy = PostPolicy(self._bucket, expires_at)
            policy.add_equals_condition("key", object_key)
            policy.add_equals_condition("Content-Type", content_type)
            policy.add_content_length_range_condition(1, maximum_size_bytes)
            fields = self._public.presigned_post_policy(policy)
            fields["key"] = object_key
            fields["Content-Type"] = content_type
            return SignedUploadForm(url=self._upload_url, fields=fields, expires_at=expires_at)

    def stat(self, object_key: str) -> StoredObjectMetadata:
        with self._telemetry.measured_span(
            "storage.stat", {"storage.operation.name": "stat"}, kind="storage"
        ):
            return self._stat(object_key)

    def _stat(self, object_key: str) -> StoredObjectMetadata:
        try:
            metadata = self._internal.stat_object(self._bucket, object_key)
        except Exception as error:  # MinIO intentionally remains behind the boundary.
            if getattr(error, "code", None) in {"NoSuchKey", "NoSuchObject"}:
                raise ObjectNotFound from error
            raise
        if metadata.size is None:
            raise RuntimeError("Object storage did not report an object size")
        return StoredObjectMetadata(size_bytes=metadata.size, content_type=metadata.content_type)

    def read(self, object_key: str, *, maximum_size_bytes: int) -> bytes:
        with self._telemetry.measured_span(
            "storage.read", {"storage.operation.name": "read"}, kind="storage"
        ):
            return self._read(object_key, maximum_size_bytes=maximum_size_bytes)

    def _read(self, object_key: str, *, maximum_size_bytes: int) -> bytes:
        try:
            response = self._internal.get_object(self._bucket, object_key)
        except Exception as error:
            if getattr(error, "code", None) in {"NoSuchKey", "NoSuchObject"}:
                raise ObjectNotFound from error
            raise
        try:
            payload = response.read(maximum_size_bytes + 1)
        finally:
            response.close()
            response.release_conn()
        if len(payload) > maximum_size_bytes:
            raise ValueError("Stored object exceeds the configured maximum")
        return payload

    def delete(self, object_key: str) -> None:
        with self._telemetry.measured_span(
            "storage.delete", {"storage.operation.name": "delete"}, kind="storage"
        ):
            self._internal.remove_object(self._bucket, object_key)
