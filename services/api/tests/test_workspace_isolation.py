from dataclasses import replace
from typing import Any, cast
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from resolvelab_api.auth import AuthenticatedSubject, InvalidAccessToken
from resolvelab_api.config import Settings
from resolvelab_api.datasets import DatasetRepository
from resolvelab_api.evaluation import InMemorySampleAdmissionStore
from resolvelab_api.main import create_app
from resolvelab_api.workspaces import DatasetResponse, RunResponse, WorkspaceResponse

OWNER_A_WORKSPACE = UUID("10000000-0000-4000-8000-000000000001")
OWNER_B_WORKSPACE = UUID("20000000-0000-4000-8000-000000000002")
OWNER_B_DATASET = UUID("20000000-0000-4000-8000-000000000003")
OWNER_B_RUN = UUID("20000000-0000-4000-8000-000000000004")
MISSING_DATASET = UUID("30000000-0000-4000-8000-000000000003")
RELATED_ID = "40000000-0000-4000-8000-000000000004"


class FakeTokenVerifier:
    def verify(self, token: str) -> AuthenticatedSubject:
        subjects = {"owner-a-token": "owner-a", "owner-b-token": "owner-b"}
        subject = subjects.get(token)
        if subject is None:
            raise InvalidAccessToken
        return AuthenticatedSubject(subject=subject)


class InMemoryWorkspaceRepository:
    def __init__(self) -> None:
        self.workspaces = {
            "owner-a": WorkspaceResponse(
                workspace_id=OWNER_A_WORKSPACE,
                name="ReplyGauge workspace",
                dataset_count=0,
                run_count=0,
            ),
            "owner-b": WorkspaceResponse(
                workspace_id=OWNER_B_WORKSPACE,
                name="ReplyGauge workspace",
                dataset_count=1,
                run_count=1,
            ),
        }
        self.datasets = {
            OWNER_B_DATASET: (
                OWNER_B_WORKSPACE,
                DatasetResponse(
                    dataset_id=OWNER_B_DATASET,
                    name="Synthetic support set",
                    source_type="synthetic",
                ),
            )
        }
        self.runs = {
            OWNER_B_RUN: (
                OWNER_B_WORKSPACE,
                RunResponse(
                    run_id=OWNER_B_RUN,
                    dataset_id=OWNER_B_DATASET,
                    status="succeeded",
                ),
            )
        }

    def ensure_for_owner(self, owner_user_id: str) -> WorkspaceResponse:
        return self.workspaces[owner_user_id]

    def get_dataset(self, workspace_id: UUID, dataset_id: UUID) -> DatasetResponse | None:
        resource = self.datasets.get(dataset_id)
        if resource is None or resource[0] != workspace_id:
            return None
        return resource[1]

    def get_run(self, workspace_id: UUID, run_id: UUID) -> RunResponse | None:
        resource = self.runs.get(run_id)
        if resource is None or resource[0] != workspace_id:
            return None
        return resource[1]

    def close(self) -> None:
        pass


class DeniedDatasetRepository:
    """Return the same absence for another workspace's ID and a random ID."""

    def get_upload(self, workspace_id: UUID, dataset_id: UUID) -> None:
        del workspace_id, dataset_id
        return None

    def approve_privacy(
        self, *, workspace_id: UUID, dataset_id: UUID, approver_user_id: str
    ) -> None:
        del workspace_id, dataset_id, approver_user_id
        return None

    def close(self) -> None:
        pass


def test_private_workspace_models_reject_extra_fields() -> None:
    with pytest.raises(ValueError):
        WorkspaceResponse(
            workspace_id=OWNER_A_WORKSPACE,
            name="ReplyGauge workspace",
            dataset_count=0,
            run_count=0,
            private_ticket_text="must not be accepted",
        )


@pytest.mark.anyio
async def test_private_route_requires_a_valid_bearer_token() -> None:
    app = create_app(
        token_verifier=FakeTokenVerifier(),
        workspace_repository=InMemoryWorkspaceRepository(),
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        missing = await client.get("/api/v1/workspaces/current")
        invalid = await client.get(
            "/api/v1/workspaces/current", headers={"Authorization": "Bearer invalid"}
        )

    assert missing.status_code == invalid.status_code == 401
    assert missing.json() == invalid.json() == {"detail": "Authentication required"}
    assert missing.headers["www-authenticate"] == "Bearer"


@pytest.mark.anyio
async def test_authenticated_owner_can_read_their_workspace() -> None:
    app = create_app(
        token_verifier=FakeTokenVerifier(),
        workspace_repository=InMemoryWorkspaceRepository(),
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            "/api/v1/workspaces/current",
            headers={"Authorization": "Bearer owner-a-token"},
        )

    assert response.status_code == 200
    assert response.json() == {
        "contract_version": "1.0.0",
        "workspace_id": str(OWNER_A_WORKSPACE),
        "name": "ReplyGauge workspace",
        "role": "owner",
        "dataset_count": 0,
        "run_count": 0,
    }


@pytest.mark.anyio
async def test_private_routes_apply_hashed_client_and_workspace_limits() -> None:
    store = InMemorySampleAdmissionStore()
    settings = replace(
        Settings(),
        private_ip_rate_limit_requests=1,
        private_workspace_rate_limit_requests=5,
    )
    app = create_app(
        settings=settings,
        token_verifier=FakeTokenVerifier(),
        workspace_repository=InMemoryWorkspaceRepository(),
        sample_admission_store=store,
    )
    headers = {"Authorization": "Bearer owner-a-token"}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        allowed = await client.get("/api/v1/workspaces/current", headers=headers)
        rejected = await client.get("/api/v1/workspaces/current", headers=headers)

    assert allowed.status_code == 200
    assert rejected.status_code == 429
    assert rejected.headers["retry-after"]
    assert all("127.0.0.1" not in key[0] for key in store._buckets)
    assert all(str(OWNER_A_WORKSPACE) not in key[0] for key in store._buckets)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("path", "missing_path"),
    [
        (
            f"/api/v1/datasets/{OWNER_B_DATASET}",
            "/api/v1/datasets/30000000-0000-4000-8000-000000000003",
        ),
        (
            f"/api/v1/runs/{OWNER_B_RUN}",
            "/api/v1/runs/30000000-0000-4000-8000-000000000004",
        ),
    ],
)
async def test_cross_workspace_resource_looks_identical_to_missing_resource(
    path: str, missing_path: str
) -> None:
    app = create_app(
        token_verifier=FakeTokenVerifier(),
        workspace_repository=InMemoryWorkspaceRepository(),
    )
    headers = {"Authorization": "Bearer owner-a-token"}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        cross_workspace = await client.get(path, headers=headers)
        genuinely_missing = await client.get(missing_path, headers=headers)

    assert cross_workspace.status_code == genuinely_missing.status_code == 404
    assert cross_workspace.json() == genuinely_missing.json() == {"detail": "Resource not found"}


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("method", "path_suffix", "payload"),
    [
        ("POST", "/validate", {"column_mapping": {}}),
        ("POST", "/privacy/scan", {"acknowledge_synthetic_only": True}),
        (
            "POST",
            "/privacy/approve",
            {
                "accept_residual_risk": True,
                "confirm_mapping": True,
                "confirm_redacted_preview": True,
            },
        ),
        ("DELETE", "", None),
        ("POST", "/categories/discover", {}),
        ("POST", "/opportunities/score", {"analysis_id": RELATED_ID}),
        ("POST", "/workflow-candidates/generate", {"scoring_id": RELATED_ID}),
        (
            "POST",
            "/evidence/retrieve",
            {"category_id": RELATED_ID, "ticket_id": RELATED_ID},
        ),
        (
            "POST",
            "/evidence/verify-citations",
            {
                "evidence_pack_id": RELATED_ID,
                "claims": [
                    {
                        "claim_id": "synthetic-claim",
                        "evidence_ids": [],
                        "text": "Synthetic claim for authorization testing.",
                    }
                ],
            },
        ),
        ("POST", "/draft-decisions/generate", {"category_id": RELATED_ID}),
        ("POST", "/held-out-evaluations", {"generation_id": RELATED_ID}),
    ],
)
async def test_every_private_dataset_operation_hides_cross_workspace_existence(
    method: str, path_suffix: str, payload: dict[str, Any] | None
) -> None:
    app = create_app(
        token_verifier=FakeTokenVerifier(),
        workspace_repository=InMemoryWorkspaceRepository(),
        dataset_repository=cast(DatasetRepository, DeniedDatasetRepository()),
    )
    headers = {"Authorization": "Bearer owner-a-token"}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        cross_workspace = await client.request(
            method,
            f"/api/v1/datasets/{OWNER_B_DATASET}{path_suffix}",
            headers=headers,
            json=payload,
        )
        genuinely_missing = await client.request(
            method,
            f"/api/v1/datasets/{MISSING_DATASET}{path_suffix}",
            headers=headers,
            json=payload,
        )

    assert cross_workspace.status_code == genuinely_missing.status_code
    assert cross_workspace.status_code in {404, 409}
    assert cross_workspace.json() == genuinely_missing.json()
