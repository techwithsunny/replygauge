"""Provider-neutral private object storage boundary for upload ingestion."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

from minio import Minio
from resolvelab_worker.telemetry import Telemetry, inert_telemetry

from .config import Settings


@dataclass(frozen=True, slots=True)
class SignedUploadRequest:
    """Short-lived browser request without exposing storage credentials."""

    url: str
    headers: dict[str, str]
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class StoredObjectMetadata:
    """Observed storage properties used to reject declaration mismatches."""

    size_bytes: int
    content_type: str | None


class ObjectNotFound(Exception):
    """Raised when an opaque object key does not exist in private storage."""


class ObjectStore(Protocol):
    def create_upload_request(
        self,
        *,
        object_key: str,
        content_type: str,
        lifetime: timedelta,
    ) -> SignedUploadRequest: ...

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
        self._telemetry = telemetry or inert_telemetry("resolvelab-api")

    def create_upload_request(
        self,
        *,
        object_key: str,
        content_type: str,
        lifetime: timedelta,
    ) -> SignedUploadRequest:
        with self._telemetry.measured_span(
            "storage.create_upload_request",
            {"storage.operation.name": "create_upload_request"},
            kind="storage",
        ):
            expires_at = datetime.now(UTC) + lifetime
            url = self._public.presigned_put_object(
                self._bucket,
                object_key,
                expires=lifetime,
            )
            return SignedUploadRequest(
                url=url,
                headers={"Content-Type": content_type},
                expires_at=expires_at,
            )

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
