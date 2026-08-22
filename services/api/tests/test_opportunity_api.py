"""Authenticated opportunity-scoring API tests."""

from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid5

import pytest
from httpx import ASGITransport, AsyncClient
from resolvelab_api.auth import AuthenticatedSubject, InvalidAccessToken
from resolvelab_api.datasets import UploadDataset
from resolvelab_api.main import create_app
from resolvelab_api.opportunities import OpportunityScoringResponse
from resolvelab_api.workspaces import WorkspaceResponse
from resolvelab_worker.opportunities import (
    OpportunityCategory,
    OpportunityScoring,
    OpportunityTicket,
)

WORKSPACE_A = UUID("10000000-0000-4000-8000-000000000001")
WORKSPACE_B = UUID("20000000-0000-4000-8000-000000000002")
DATASET_ID = UUID("30000000-0000-4000-8000-000000000003")
ANALYSIS_ID = UUID("40000000-0000-4000-8000-000000000004")


class FakeTokenVerifier:
    def verify(self, token: str) -> AuthenticatedSubject:
        if token not in {"owner-a-token", "owner-b-token"}:
            raise InvalidAccessToken
        return AuthenticatedSubject(subject=token.removesuffix("-token"))


class InMemoryWorkspaceRepository:
    def ensure_for_owner(self, owner_user_id: str) -> WorkspaceResponse:
        return WorkspaceResponse(
            workspace_id=WORKSPACE_A if owner_user_id == "owner-a" else WORKSPACE_B,
            name="ReplyGauge workspace",
            dataset_count=1,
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


class ApprovedDatasetRepository:
    def get_upload(self, workspace_id: UUID, dataset_id: UUID) -> UploadDataset | None:
        if workspace_id != WORKSPACE_A or dataset_id != DATASET_ID:
            return None
        now = datetime.now(UTC)
        return UploadDataset(
            dataset_id=DATASET_ID,
            workspace_id=WORKSPACE_A,
            name="Synthetic scoring fixture",
            raw_object_key="private/opaque.csv",
            declared_size_bytes=1_024,
            content_type="text/csv",
            raw_delete_due_at=now,
            validation_status="valid",
            content_hash="a" * 64,
            privacy_status="approved",
            raw_deleted_at=now,
        )

    def close(self) -> None:
        pass


class InMemoryOpportunityRepository:
    def __init__(self) -> None:
        safe = _category("Product how to")
        security = _category("Suspected security issue")
        self.categories = (safe, security)
        self.tickets = _tickets(safe) + _tickets(security)
        self.scorings: dict[UUID, OpportunityScoringResponse] = {}
        self.save_count = 0

    def load_inputs(
        self, *, workspace_id: UUID, dataset_id: UUID, analysis_id: UUID
    ) -> tuple[tuple[OpportunityCategory, ...], tuple[OpportunityTicket, ...]]:
        if workspace_id != WORKSPACE_A or dataset_id != DATASET_ID or analysis_id != ANALYSIS_ID:
            return (), ()
        return self.categories, self.tickets

    def get_scoring(
        self, *, workspace_id: UUID, scoring_id: UUID
    ) -> OpportunityScoringResponse | None:
        if workspace_id != WORKSPACE_A:
            return None
        return self.scorings.get(scoring_id)

    def save_scoring(
        self,
        *,
        workspace_id: UUID,
        dataset_id: UUID,
        scoring: OpportunityScoring,
        response: OpportunityScoringResponse,
    ) -> None:
        assert workspace_id == WORKSPACE_A
        assert dataset_id == DATASET_ID
        self.scorings[scoring.scoring_id] = response
        self.save_count += 1

    def close(self) -> None:
        pass


@pytest.mark.anyio
async def test_opportunity_route_is_scoped_visible_and_idempotent() -> None:
    opportunities = InMemoryOpportunityRepository()
    app = create_app(
        token_verifier=FakeTokenVerifier(),
        workspace_repository=InMemoryWorkspaceRepository(),
        dataset_repository=ApprovedDatasetRepository(),  # type: ignore[arg-type]
        opportunity_repository=opportunities,
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        first = await client.post(
            f"/api/v1/datasets/{DATASET_ID}/opportunities/score",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"analysis_id": str(ANALYSIS_ID)},
        )
        repeated = await client.post(
            f"/api/v1/datasets/{DATASET_ID}/opportunities/score",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"analysis_id": str(ANALYSIS_ID)},
        )
        denied = await client.post(
            f"/api/v1/datasets/{DATASET_ID}/opportunities/score",
            headers={"Authorization": "Bearer owner-b-token"},
            json={"analysis_id": str(ANALYSIS_ID)},
        )

    assert first.status_code == 200
    assert repeated.json() == first.json()
    assert opportunities.save_count == 1
    assert denied.status_code == 404
    payload = first.json()
    assert payload["scoring_version"] == "opportunity-scoring-v1"
    assert len(payload["opportunities"][0]["components"]) == 7
    security = next(
        item for item in payload["opportunities"] if item["category_name"].startswith("Suspected")
    )
    assert security["mandatory_review"] is True
    assert security["risk_flags"] == ["security"]
    assert "train tickets only" in payload["methodology_note"]


def _category(name: str) -> OpportunityCategory:
    return OpportunityCategory(
        category_id=uuid5(NAMESPACE_URL, f"resolvelab:test:api-category:{name}"),
        category_key=name.casefold().replace(" ", "-"),
        name=name,
        disposition="stable",
        train_count=6,
        stability_score=0.9,
        historical_labels=(name.casefold().replace(" ", "_"),),
    )


def _tickets(category: OpportunityCategory) -> tuple[OpportunityTicket, ...]:
    return tuple(
        OpportunityTicket(
            ticket_id=uuid5(NAMESPACE_URL, f"resolvelab:test:api-ticket:{category.name}:{index}"),
            category_id=category.category_id,
            subject=category.name,
            body=f"A redacted {category.name.casefold()} example.",
            agent_reply="Follow the documented synthetic steps.",
            resolution_text="Followed the documented synthetic steps.",
            resolution_minutes=30,
            knowledge_refs=("kb-synthetic-v1",),
        )
        for index in range(category.train_count)
    )
