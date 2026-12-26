import csv
import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from io import StringIO
from uuid import NAMESPACE_URL, UUID, uuid5

import pytest
from httpx import ASGITransport, AsyncClient
from resolvelab_api.auth import AuthenticatedSubject, InvalidAccessToken
from resolvelab_api.categories import CategoryAnalysisResponse
from resolvelab_api.datasets import DatasetDeletionRecord, PrivacyApprovalRecord, UploadDataset
from resolvelab_api.ingestion import (
    MAXIMUM_UPLOAD_BYTES,
    escape_spreadsheet_formula,
    validate_csv,
)
from resolvelab_api.main import create_app
from resolvelab_api.object_storage import (
    ObjectNotFound,
    SignedUploadRequest,
    StoredObjectMetadata,
)
from resolvelab_api.workspaces import WorkspaceResponse
from resolvelab_worker.categories import CategoryAnalysis, RedactedTicket
from resolvelab_worker.privacy import DeterministicPrivacyService

WORKSPACE_A = UUID("10000000-0000-4000-8000-000000000001")
WORKSPACE_B = UUID("20000000-0000-4000-8000-000000000002")


class FakeTokenVerifier:
    def verify(self, token: str) -> AuthenticatedSubject:
        if token not in {"owner-a-token", "owner-b-token"}:
            raise InvalidAccessToken
        return AuthenticatedSubject(
            subject=token.removesuffix("-token"),
            email_verified=True,
        )


class UnverifiedTokenVerifier:
    def verify(self, token: str) -> AuthenticatedSubject:
        if token != "owner-a-token":  # noqa: S105 - synthetic test bearer fixture
            raise InvalidAccessToken
        return AuthenticatedSubject(subject="owner-a", email_verified=False)


class InMemoryWorkspaceRepository:
    def ensure_for_owner(self, owner_user_id: str) -> WorkspaceResponse:
        workspace_id = WORKSPACE_A if owner_user_id == "owner-a" else WORKSPACE_B
        return WorkspaceResponse(
            workspace_id=workspace_id,
            name="ReplyGauge workspace",
            dataset_count=0,
            run_count=0,
        )

    def get_dataset(self, workspace_id: UUID, dataset_id: UUID) -> None:
        del workspace_id, dataset_id
        return None

    def get_run(self, workspace_id: UUID, run_id: UUID) -> None:
        del workspace_id, run_id
        return None

    def close(self) -> None:
        pass


class InMemoryDatasetRepository:
    def __init__(self) -> None:
        self.uploads: dict[UUID, UploadDataset] = {}
        self.reports: dict[UUID, dict[str, object]] = {}
        self.redacted_rows: dict[UUID, tuple[dict[str, str], ...]] = {}
        self.approvals: list[PrivacyApprovalRecord] = []

    def create_upload(
        self,
        *,
        dataset_id: UUID,
        workspace_id: UUID,
        name: str,
        raw_object_key: str,
        declared_size_bytes: int,
        content_type: str,
        raw_delete_due_at: datetime,
        actor_user_id: str,
    ) -> UploadDataset:
        assert actor_user_id in {"owner-a", "owner-b"}
        candidate = UploadDataset(
            dataset_id=dataset_id,
            workspace_id=workspace_id,
            name=name,
            raw_object_key=raw_object_key,
            declared_size_bytes=declared_size_bytes,
            content_type=content_type,
            raw_delete_due_at=raw_delete_due_at,
            validation_status="pending",
        )
        existing = self.uploads.setdefault(dataset_id, candidate)
        if (
            existing.workspace_id != workspace_id
            or existing.declared_size_bytes != declared_size_bytes
            or existing.name != name
        ):
            raise ValueError
        return existing

    def get_upload(self, workspace_id: UUID, dataset_id: UUID) -> UploadDataset | None:
        upload = self.uploads.get(dataset_id)
        if upload is None or upload.workspace_id != workspace_id:
            return None
        return upload

    def save_validation(self, **values: object) -> bool:
        dataset_id = values["dataset_id"]
        workspace_id = values["workspace_id"]
        assert isinstance(dataset_id, UUID)
        assert isinstance(workspace_id, UUID)
        if self.get_upload(workspace_id, dataset_id) is None:
            return False
        report = values["report"]
        assert isinstance(report, dict)
        self.reports[dataset_id] = report
        upload = self.uploads[dataset_id]
        mapping = values["mapping"]
        content_hash = values["content_hash"]
        validation_status = values["validation_status"]
        assert isinstance(mapping, dict)
        assert isinstance(content_hash, str)
        assert isinstance(validation_status, str)
        invalidates_privacy = (
            upload.content_hash != content_hash
            or upload.mapping != mapping
            or validation_status != "valid"
        )
        self.uploads[dataset_id] = replace(
            upload,
            content_hash=content_hash,
            mapping=mapping,
            validation_status=validation_status,
            privacy_status="pending" if invalidates_privacy else upload.privacy_status,
            redaction_version=None if invalidates_privacy else upload.redaction_version,
            privacy_scan_mapping_hash=(
                None if invalidates_privacy else upload.privacy_scan_mapping_hash
            ),
        )
        if invalidates_privacy:
            self.redacted_rows.pop(dataset_id, None)
        return True

    def save_privacy_scan(self, **values: object) -> bool:
        dataset_id = values["dataset_id"]
        workspace_id = values["workspace_id"]
        rows = values["rows"]
        report = values["report"]
        assert isinstance(dataset_id, UUID)
        assert isinstance(workspace_id, UUID)
        assert isinstance(rows, tuple)
        assert isinstance(report, dict)
        if self.get_upload(workspace_id, dataset_id) is None:
            return False
        self.redacted_rows[dataset_id] = rows
        self.reports[dataset_id] = report
        self.uploads[dataset_id] = replace(
            self.uploads[dataset_id],
            privacy_status="awaiting_approval",
            redaction_version=str(values["detector_version"]),
            privacy_scan_mapping_hash=_mapping_hash(values["mapping"]),
        )
        return True

    def approve_privacy(
        self, *, workspace_id: UUID, dataset_id: UUID, approver_user_id: str
    ) -> PrivacyApprovalRecord | None:
        upload = self.get_upload(workspace_id, dataset_id)
        if (
            upload is None
            or upload.privacy_status != "awaiting_approval"
            or upload.content_hash is None
            or upload.redaction_version is None
            or upload.raw_deleted_at is None
            or upload.privacy_scan_mapping_hash != _mapping_hash(upload.mapping)
        ):
            return None
        approval = PrivacyApprovalRecord(
            dataset_id=dataset_id,
            approved_at=datetime.now(UTC),
            approver_user_id=approver_user_id,
            dataset_hash=upload.content_hash,
            mapping_hash=upload.privacy_scan_mapping_hash,
            redaction_version=upload.redaction_version,
        )
        self.approvals.append(approval)
        self.uploads[dataset_id] = replace(upload, privacy_status="approved")
        return approval

    def mark_raw_deleted(
        self, *, workspace_id: UUID, dataset_id: UUID, reason: str, actor_user_id: str
    ) -> datetime | None:
        del reason, actor_user_id
        upload = self.get_upload(workspace_id, dataset_id)
        if upload is None:
            return None
        deleted_at = datetime.now(UTC)
        self.uploads[dataset_id] = replace(upload, raw_deleted_at=deleted_at)
        return deleted_at

    def mark_privacy_failed(
        self, *, workspace_id: UUID, dataset_id: UUID, failure_code: str
    ) -> bool:
        del failure_code
        upload = self.get_upload(workspace_id, dataset_id)
        if upload is None:
            return False
        self.uploads[dataset_id] = replace(upload, privacy_status="rejected")
        self.redacted_rows.pop(dataset_id, None)
        return True

    def request_deletion(self, *, workspace_id: UUID, dataset_id: UUID) -> None:
        raise NotImplementedError

    def delete_dataset(
        self, *, workspace_id: UUID, dataset_id: UUID, actor_user_id: str
    ) -> DatasetDeletionRecord | None:
        del actor_user_id
        upload = self.get_upload(workspace_id, dataset_id)
        if upload is None:
            return None
        completed_at = datetime.now(UTC)
        self.uploads.pop(dataset_id)
        self.redacted_rows.pop(dataset_id, None)
        self.reports.pop(dataset_id, None)
        return DatasetDeletionRecord(
            dataset_id=dataset_id,
            completed_at=completed_at,
            raw_object_deleted=True,
        )

    def close(self) -> None:
        pass


class InMemoryObjectStore:
    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}
        self.last_upload_key: str | None = None

    def create_upload_request(
        self,
        *,
        object_key: str,
        content_type: str,
        lifetime: timedelta,
    ) -> SignedUploadRequest:
        self.last_upload_key = object_key
        return SignedUploadRequest(
            url="http://localhost:9000/resolvelab-local/raw/opaque.csv?signature=synthetic",
            headers={"Content-Type": content_type},
            expires_at=datetime.now(UTC) + lifetime,
        )

    def stat(self, object_key: str) -> StoredObjectMetadata:
        try:
            payload, content_type = self.objects[object_key]
        except KeyError as error:
            raise ObjectNotFound from error
        return StoredObjectMetadata(size_bytes=len(payload), content_type=content_type)

    def read(self, object_key: str, *, maximum_size_bytes: int) -> bytes:
        payload, _ = self.objects[object_key]
        if len(payload) > maximum_size_bytes:
            raise ValueError
        return payload

    def delete(self, object_key: str) -> None:
        self.objects.pop(object_key, None)


class InMemoryCategoryRepository:
    def __init__(self, datasets: InMemoryDatasetRepository) -> None:
        self.datasets = datasets
        self.embeddings: dict[str, tuple[float, ...]] = {}
        self.analyses: dict[UUID, CategoryAnalysisResponse] = {}

    def load_tickets(self, *, workspace_id: UUID, dataset_id: UUID) -> tuple[RedactedTicket, ...]:
        upload = self.datasets.get_upload(workspace_id, dataset_id)
        if upload is None:
            return ()
        return tuple(
            RedactedTicket(
                ticket_id=uuid5(
                    NAMESPACE_URL, f"resolvelab:{dataset_id}:redacted-row:{row_number}"
                ),
                subject=row.get("subject", ""),
                body=row["body"],
                historical_category=row.get("category") or None,
                source_ticket_id=row.get("ticket_id") or None,
            )
            for row_number, row in enumerate(self.datasets.redacted_rows[dataset_id], start=1)
        )

    def load_embeddings(
        self, *, workspace_id: UUID, dataset_id: UUID, provider_version: str
    ) -> dict[str, tuple[float, ...]]:
        del workspace_id, dataset_id, provider_version
        return dict(self.embeddings)

    def get_analysis(
        self, *, workspace_id: UUID, analysis_id: UUID
    ) -> CategoryAnalysisResponse | None:
        del workspace_id
        return self.analyses.get(analysis_id)

    def save_analysis(
        self,
        *,
        workspace_id: UUID,
        dataset_id: UUID,
        analysis: CategoryAnalysis,
        response: CategoryAnalysisResponse,
    ) -> None:
        del workspace_id, dataset_id
        self.embeddings.update(
            {item.text_hash: item.vector for item in analysis.embeddings_to_cache}
        )
        self.analyses[analysis.analysis_id] = response

    def close(self) -> None:
        pass


def synthetic_csv(*, row_count: int = 100, formula: bool = False) -> bytes:
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["ticket_id", "body", "agent_reply"])
    for index in range(row_count):
        body = "=unsafe()" if formula and index == 0 else f"Synthetic issue {index}"
        writer.writerow([f"SYN-{index:04d}", body, f"Synthetic answer {index}"])
    return output.getvalue().encode()


def test_csv_validator_accepts_supported_synthetic_fixture() -> None:
    dataset_id = UUID("30000000-0000-4000-8000-000000000003")
    result = validate_csv(dataset_id=dataset_id, payload=synthetic_csv(), requested_mapping={})

    assert result.response.status == "valid"
    assert result.response.row_count == 100
    assert result.response.column_count == 3
    assert result.response.suggested_mapping == {
        "ticket_id": "ticket_id",
        "body": "body",
        "agent_reply": "agent_reply",
    }
    assert result.response.reply_evaluation_available is True


@pytest.mark.parametrize(
    ("payload", "code"),
    [
        (b"\xff\xfe", "invalid_encoding"),
        (b"ticket_id,body\n1,only-one-row\n", "too_few_rows"),
        (
            b"ticket_id,body\n" + b"1,valid\n" * 100 + b'2,"unterminated\n3,"unterminated\n',
            "malformed_rows",
        ),
    ],
)
def test_csv_validator_rejects_unsafe_shapes(payload: bytes, code: str) -> None:
    result = validate_csv(
        dataset_id=UUID("30000000-0000-4000-8000-000000000003"),
        payload=payload,
        requested_mapping={},
    )

    assert result.response.status == "invalid"
    assert code in {issue.code for issue in result.response.issues}


def test_csv_validator_rejects_oversized_payload_before_parsing() -> None:
    result = validate_csv(
        dataset_id=UUID("30000000-0000-4000-8000-000000000003"),
        payload=b"x" * (MAXIMUM_UPLOAD_BYTES + 1),
        requested_mapping={},
    )

    assert result.response.status == "invalid"
    assert [issue.code for issue in result.response.issues] == ["file_too_large"]


@pytest.mark.parametrize("signature", [b"\x1f\x8b", b"BZh", b"PK\x03\x04", b"\xfd7zXZ\x00"])
def test_csv_validator_rejects_compressed_or_archive_signatures(signature: bytes) -> None:
    result = validate_csv(
        dataset_id=UUID("30000000-0000-4000-8000-000000000003"),
        payload=signature + b"synthetic-compressed-content",
        requested_mapping={},
    )

    assert result.response.status == "invalid"
    assert [issue.code for issue in result.response.issues] == ["compressed_input_unsupported"]


@pytest.mark.parametrize(
    ("payload", "code"),
    [
        (
            (",".join(["body", *[f"field_{index}" for index in range(50)]]) + "\n").encode()
            + (",".join(["Synthetic issue", *["value"] * 50]) + "\n").encode() * 100,
            "too_many_columns",
        ),
        (
            b"ticket_id,body\n"
            + f"SYN-0000,{'x' * 20_001}\n".encode()
            + b"SYN-0001,Synthetic issue\n" * 99,
            "oversized_cells",
        ),
    ],
)
def test_csv_validator_enforces_column_and_cell_limits(payload: bytes, code: str) -> None:
    result = validate_csv(
        dataset_id=UUID("30000000-0000-4000-8000-000000000003"),
        payload=payload,
        requested_mapping={},
    )

    assert result.response.status == "invalid"
    assert code in {issue.code for issue in result.response.issues}


def test_formula_like_values_are_flagged_and_exports_are_neutralised() -> None:
    result = validate_csv(
        dataset_id=UUID("30000000-0000-4000-8000-000000000003"),
        payload=synthetic_csv(formula=True),
        requested_mapping={},
    )

    assert result.response.status == "valid"
    assert "formula_like_values" in {issue.code for issue in result.response.issues}
    assert escape_spreadsheet_formula("=SUM(A1:A2)") == "'=SUM(A1:A2)"
    assert escape_spreadsheet_formula("ordinary text") == "ordinary text"


@pytest.mark.anyio
async def test_signed_upload_and_validation_are_workspace_scoped(
    caplog: pytest.LogCaptureFixture,
) -> None:
    datasets = InMemoryDatasetRepository()
    objects = InMemoryObjectStore()
    app = create_app(
        token_verifier=FakeTokenVerifier(),
        workspace_repository=InMemoryWorkspaceRepository(),
        dataset_repository=datasets,
        object_store=objects,
    )
    owner_a_headers = {
        "Authorization": "Bearer owner-a-token",
        "Idempotency-Key": "synthetic-upload-0001",
    }
    canary = "private-canary-never-log@example.invalid"
    csv_payload = synthetic_csv().replace(b"Synthetic issue 0", canary.encode())
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        intent = await client.post(
            "/api/v1/datasets/upload-url",
            headers=owner_a_headers,
            json={
                "declared_size_bytes": len(csv_payload),
                "content_type": "text/csv",
                "dataset_name": "Synthetic validation fixture",
            },
        )
        assert intent.status_code == 201
        payload = intent.json()
        assert payload["contract_version"] == "1.1.0"
        assert payload["upload_method"] == "PUT"
        assert payload["upload_headers"] == {"Content-Type": "text/csv"}
        assert "form_fields" not in payload
        dataset_id = UUID(payload["dataset_id"])
        assert objects.last_upload_key is not None
        object_key = objects.last_upload_key
        objects.objects[object_key] = (csv_payload, "text/csv")

        validated = await client.post(
            f"/api/v1/datasets/{dataset_id}/validate",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"column_mapping": {}},
        )
        cross_workspace = await client.post(
            f"/api/v1/datasets/{dataset_id}/validate",
            headers={"Authorization": "Bearer owner-b-token"},
            json={"column_mapping": {}},
        )

    assert validated.status_code == 200
    assert validated.json()["status"] == "valid"
    assert cross_workspace.status_code == 404
    assert cross_workspace.json() == {"detail": "Resource not found"}
    assert canary not in caplog.text


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("declared_size", "stored_payload", "stored_type", "expected_detail"),
    [
        (64, b"x" * 65, "text/csv", "Uploaded object exceeds its declared size"),
        (
            64,
            b"ticket_id,body\nsynthetic-1,Example\n",
            "application/json",
            "Uploaded object content type does not match the signed request",
        ),
    ],
)
async def test_rejected_put_is_deleted_before_validation(
    declared_size: int,
    stored_payload: bytes,
    stored_type: str,
    expected_detail: str,
) -> None:
    datasets = InMemoryDatasetRepository()
    objects = InMemoryObjectStore()
    app = create_app(
        token_verifier=FakeTokenVerifier(),
        workspace_repository=InMemoryWorkspaceRepository(),
        dataset_repository=datasets,
        object_store=objects,
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        intent = await client.post(
            "/api/v1/datasets/upload-url",
            headers={
                "Authorization": "Bearer owner-a-token",
                "Idempotency-Key": "synthetic-rejected-put",
            },
            json={"declared_size_bytes": declared_size, "content_type": "text/csv"},
        )
        dataset_id = UUID(intent.json()["dataset_id"])
        assert objects.last_upload_key is not None
        objects.objects[objects.last_upload_key] = (stored_payload, stored_type)

        response = await client.post(
            f"/api/v1/datasets/{dataset_id}/validate",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"column_mapping": {}},
        )

    assert response.status_code == 422
    assert response.json() == {"detail": expected_detail}
    assert objects.objects == {}
    assert datasets.uploads[dataset_id].raw_deleted_at is not None


@pytest.mark.anyio
async def test_upload_intent_requires_verified_email_before_creating_a_record() -> None:
    datasets = InMemoryDatasetRepository()
    app = create_app(
        token_verifier=UnverifiedTokenVerifier(),
        workspace_repository=InMemoryWorkspaceRepository(),
        dataset_repository=datasets,
        object_store=InMemoryObjectStore(),
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/v1/datasets/upload-url",
            headers={
                "Authorization": "Bearer owner-a-token",
                "Idempotency-Key": "synthetic-unverified-owner",
            },
            json={
                "declared_size_bytes": 1_024,
                "content_type": "text/csv",
                "dataset_name": "Synthetic validation fixture",
            },
        )

    assert response.status_code == 403
    assert response.json() == {"detail": "Verify your email before uploading data"}
    assert datasets.uploads == {}


@pytest.mark.anyio
async def test_upload_intent_is_idempotent_and_rejects_reuse_for_different_input() -> None:
    datasets = InMemoryDatasetRepository()
    app = create_app(
        token_verifier=FakeTokenVerifier(),
        workspace_repository=InMemoryWorkspaceRepository(),
        dataset_repository=datasets,
        object_store=InMemoryObjectStore(),
    )
    headers = {
        "Authorization": "Bearer owner-a-token",
        "Idempotency-Key": "synthetic-upload-0002",
    }
    request = {
        "declared_size_bytes": 1_024,
        "content_type": "text/csv",
        "dataset_name": "Synthetic validation fixture",
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        first = await client.post("/api/v1/datasets/upload-url", headers=headers, json=request)
        repeated = await client.post("/api/v1/datasets/upload-url", headers=headers, json=request)
        conflict = await client.post(
            "/api/v1/datasets/upload-url",
            headers=headers,
            json={**request, "declared_size_bytes": 2_048},
        )

    assert first.status_code == repeated.status_code == 201
    assert first.json()["dataset_id"] == repeated.json()["dataset_id"]
    assert conflict.status_code == 409
    assert conflict.json() == {"detail": "Idempotency key already used"}


@pytest.mark.anyio
@pytest.mark.parametrize(
    "request_payload",
    [
        {"declared_size_bytes": 0, "content_type": "text/csv"},
        {"declared_size_bytes": 10 * 1024 * 1024 + 1, "content_type": "text/csv"},
        {"declared_size_bytes": 1_024, "content_type": "application/vnd.ms-excel"},
    ],
)
async def test_upload_intent_rejects_unsupported_type_and_declared_size(
    request_payload: dict[str, object],
) -> None:
    app = create_app(
        token_verifier=FakeTokenVerifier(),
        workspace_repository=InMemoryWorkspaceRepository(),
        dataset_repository=InMemoryDatasetRepository(),
        object_store=InMemoryObjectStore(),
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/v1/datasets/upload-url",
            headers={
                "Authorization": "Bearer owner-a-token",
                "Idempotency-Key": "synthetic-invalid-intent",
            },
            json=request_payload,
        )

    assert response.status_code == 422


@pytest.mark.anyio
async def test_privacy_scan_returns_only_redacted_examples_and_counts() -> None:
    datasets = InMemoryDatasetRepository()
    categories = InMemoryCategoryRepository(datasets)
    objects = InMemoryObjectStore()
    canary = "privacy-canary@example.invalid"
    app = create_app(
        token_verifier=FakeTokenVerifier(),
        workspace_repository=InMemoryWorkspaceRepository(),
        dataset_repository=datasets,
        category_repository=categories,
        object_store=objects,
        privacy_service=DeterministicPrivacyService({canary: "email"}),
    )
    csv_payload = synthetic_csv().replace(b"Synthetic issue 0", canary.encode())
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        intent = await client.post(
            "/api/v1/datasets/upload-url",
            headers={
                "Authorization": "Bearer owner-a-token",
                "Idempotency-Key": "synthetic-privacy-scan-0001",
            },
            json={
                "declared_size_bytes": len(csv_payload),
                "content_type": "text/csv",
                "dataset_name": "Synthetic privacy fixture",
            },
        )
        dataset_id = UUID(intent.json()["dataset_id"])
        assert objects.last_upload_key is not None
        objects.objects[objects.last_upload_key] = (csv_payload, "text/csv")
        validated = await client.post(
            f"/api/v1/datasets/{dataset_id}/validate",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"column_mapping": {}},
        )
        premature_approval = await client.post(
            f"/api/v1/datasets/{dataset_id}/privacy/approve",
            headers={"Authorization": "Bearer owner-a-token"},
            json={
                "confirm_mapping": True,
                "confirm_redacted_preview": True,
                "accept_residual_risk": True,
            },
        )
        premature_discovery = await client.post(
            f"/api/v1/datasets/{dataset_id}/categories/discover",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"split_seed": 20_260_817},
        )
        scanned = await client.post(
            f"/api/v1/datasets/{dataset_id}/privacy/scan",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"acknowledge_synthetic_only": True},
        )
        approved = await client.post(
            f"/api/v1/datasets/{dataset_id}/privacy/approve",
            headers={"Authorization": "Bearer owner-a-token"},
            json={
                "confirm_mapping": True,
                "confirm_redacted_preview": True,
                "accept_residual_risk": True,
            },
        )
        discovered = await client.post(
            f"/api/v1/datasets/{dataset_id}/categories/discover",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"split_seed": 20_260_817},
        )
        repeated_discovery = await client.post(
            f"/api/v1/datasets/{dataset_id}/categories/discover",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"split_seed": 20_260_817},
        )
        redacted_snapshot = str(datasets.redacted_rows[dataset_id])
        cross_workspace = await client.post(
            f"/api/v1/datasets/{dataset_id}/privacy/scan",
            headers={"Authorization": "Bearer owner-b-token"},
            json={"acknowledge_synthetic_only": True},
        )
        deleted = await client.delete(
            f"/api/v1/datasets/{dataset_id}",
            headers={"Authorization": "Bearer owner-a-token"},
        )
        after_delete = await client.post(
            f"/api/v1/datasets/{dataset_id}/validate",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"column_mapping": {}},
        )

    assert validated.status_code == 200
    assert premature_approval.status_code == 409
    assert premature_discovery.status_code == 409
    assert scanned.status_code == 200
    assert scanned.json()["entity_counts"] == {"email": 1}
    assert canary not in scanned.text
    assert "cannot guarantee" in scanned.json()["warning"]
    assert canary not in redacted_snapshot
    assert approved.status_code == 200
    assert approved.json()["approver_user_id"] == "owner-a"
    assert approved.json()["dataset_hash"] == validated.json()["content_hash"]
    assert discovered.status_code == 200
    assert discovered.json() == repeated_discovery.json()
    assert sum(discovered.json()["split"].values()) == 100
    assert "train tickets only" in discovered.json()["methodology_note"]
    assert discovered.json()["categories"]
    assert datasets.approvals[0].redaction_version == "presidio-regex-v2"
    assert objects.objects == {}
    assert cross_workspace.status_code == 404
    assert deleted.status_code == 200
    assert deleted.json()["raw_object_deleted"] is True
    assert "seven-day restore window" in deleted.json()["backup_erasure"]
    assert after_delete.status_code == 404


class ExplodingPrivacyService:
    def redact_text(self, text: str) -> tuple[str, tuple[str, ...]]:
        del text
        raise RuntimeError("synthetic detector failure")


@pytest.mark.anyio
async def test_redaction_failure_deletes_raw_object_without_leaking_failure() -> None:
    datasets = InMemoryDatasetRepository()
    objects = InMemoryObjectStore()
    app = create_app(
        token_verifier=FakeTokenVerifier(),
        workspace_repository=InMemoryWorkspaceRepository(),
        dataset_repository=datasets,
        object_store=objects,
        privacy_service=ExplodingPrivacyService(),
    )
    csv_payload = synthetic_csv()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        intent = await client.post(
            "/api/v1/datasets/upload-url",
            headers={
                "Authorization": "Bearer owner-a-token",
                "Idempotency-Key": "synthetic-redaction-failure",
            },
            json={"declared_size_bytes": len(csv_payload), "content_type": "text/csv"},
        )
        dataset_id = UUID(intent.json()["dataset_id"])
        assert objects.last_upload_key is not None
        objects.objects[objects.last_upload_key] = (csv_payload, "text/csv")
        await client.post(
            f"/api/v1/datasets/{dataset_id}/validate",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"column_mapping": {}},
        )
        response = await client.post(
            f"/api/v1/datasets/{dataset_id}/privacy/scan",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"acknowledge_synthetic_only": True},
        )

    assert response.status_code == 422
    assert response.json() == {
        "detail": "Privacy processing could not complete; the raw object was deleted"
    }
    assert objects.objects == {}
    assert datasets.uploads[dataset_id].raw_deleted_at is not None
    assert datasets.uploads[dataset_id].privacy_status == "rejected"


def _mapping_hash(value: object) -> str:
    assert isinstance(value, dict)
    payload = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()
