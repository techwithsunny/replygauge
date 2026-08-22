from datetime import UTC, datetime, timedelta

import pytest
from resolvelab_api.config import Settings
from resolvelab_api.object_storage import MinioObjectStore


class FakeMinioClient:
    def __init__(self, endpoint: str) -> None:
        self.endpoint = endpoint
        self.put_calls: list[tuple[str, str, timedelta]] = []

    def presigned_put_object(
        self,
        bucket_name: str,
        object_name: str,
        *,
        expires: timedelta,
    ) -> str:
        self.put_calls.append((bucket_name, object_name, expires))
        return f"https://{self.endpoint}/{bucket_name}/{object_name}?signature=synthetic"


def test_minio_adapter_creates_a_bounded_presigned_put_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clients: list[FakeMinioClient] = []

    def fake_minio(endpoint: str, **_: object) -> FakeMinioClient:
        client = FakeMinioClient(endpoint)
        clients.append(client)
        return client

    monkeypatch.setattr("resolvelab_api.object_storage.Minio", fake_minio)
    store = MinioObjectStore(
        Settings(
            s3_host="object-store.internal",
            s3_public_endpoint="account.eu.r2.cloudflarestorage.com",
            s3_region="auto",
            s3_secure=True,
        )
    )
    lifetime = timedelta(minutes=5)
    before = datetime.now(UTC)

    request = store.create_upload_request(
        object_key="raw/workspace/dataset.csv",
        content_type="text/csv",
        lifetime=lifetime,
    )

    assert request.url.startswith("https://account.eu.r2.cloudflarestorage.com/")
    assert request.headers == {"Content-Type": "text/csv"}
    assert before + timedelta(minutes=4, seconds=59) <= request.expires_at
    assert request.expires_at <= datetime.now(UTC) + lifetime
    assert clients[1].put_calls == [("resolvelab-local", "raw/workspace/dataset.csv", lifetime)]
