"""Typed workflow candidate generation tests."""

from datetime import UTC, datetime
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from resolvelab_api.auth import AuthenticatedSubject, InvalidAccessToken
from resolvelab_api.datasets import UploadDataset
from resolvelab_api.main import create_app
from resolvelab_api.opportunities import (
    OpportunityComponentResponse,
    OpportunityScoreResponse,
    OpportunityScoringResponse,
)
from resolvelab_api.workflow_candidates import (
    DeterministicWorkflowProposalProvider,
    WorkflowCandidateResponse,
    generate_candidates,
)
from resolvelab_api.workspaces import WorkspaceResponse
from resolvelab_contracts import WorkflowTreatment

WORKSPACE_A = UUID("10000000-0000-4000-8000-000000000001")
WORKSPACE_B = UUID("20000000-0000-4000-8000-000000000002")
DATASET_ID = UUID("30000000-0000-4000-8000-000000000003")
ANALYSIS_ID = UUID("40000000-0000-4000-8000-000000000004")
SCORING_ID = UUID("50000000-0000-4000-8000-000000000005")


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

    def get_run(self, workspace_id: UUID, run_id: UUID) -> None:
        del workspace_id, run_id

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
            name="Synthetic candidate fixture",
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


class InMemoryCandidateRepository:
    def __init__(self) -> None:
        self.scoring = _scoring()
        self.generations: dict[UUID, WorkflowCandidateResponse] = {}
        self.save_count = 0

    def get_scoring(
        self, *, workspace_id: UUID, dataset_id: UUID, scoring_id: UUID
    ) -> OpportunityScoringResponse | None:
        if workspace_id != WORKSPACE_A or dataset_id != DATASET_ID or scoring_id != SCORING_ID:
            return None
        return self.scoring

    def get_generation(
        self, *, workspace_id: UUID, generation_id: UUID
    ) -> WorkflowCandidateResponse | None:
        return self.generations.get(generation_id) if workspace_id == WORKSPACE_A else None

    def save_generation(self, *, workspace_id: UUID, response: WorkflowCandidateResponse) -> None:
        assert workspace_id == WORKSPACE_A
        self.generations[response.generation_id] = response
        self.save_count += 1

    def close(self) -> None:
        pass


class MalformedProvider:
    def propose(self, *, run_id: UUID, opportunity: OpportunityScoreResponse) -> str:
        del run_id, opportunity
        return '{"treatment":"draft_reply","steps":[]}'


def test_deterministic_generator_supports_every_treatment() -> None:
    cases = (
        _opportunity(
            "61000000-0000-4000-8000-000000000006",
            "Routing case",
            score=0.3,
            evidence=0.8,
            consistency=0.4,
            mandatory=False,
            repeatability=0.3,
        ),
        _opportunity(
            "62000000-0000-4000-8000-000000000006",
            "Enrichment case",
            score=0.3,
            evidence=0.3,
            consistency=0.4,
            mandatory=False,
        ),
        _opportunity(
            "63000000-0000-4000-8000-000000000006",
            "Draft case",
            score=0.6,
            evidence=0.8,
            consistency=0.6,
            mandatory=False,
        ),
        _opportunity(
            "64000000-0000-4000-8000-000000000006",
            "Pilot case",
            score=0.8,
            evidence=0.9,
            consistency=0.8,
            mandatory=False,
        ),
        _opportunity(
            "65000000-0000-4000-8000-000000000006",
            "Human case",
            score=0.19,
            evidence=1.0,
            consistency=0.9,
            mandatory=True,
        ),
    )
    scoring = _scoring().model_copy(update={"opportunities": cases})

    response = generate_candidates(
        scoring=scoring,
        provider=DeterministicWorkflowProposalProvider(),
    )

    assert {candidate.treatment for candidate in response.candidates} == set(WorkflowTreatment)


@pytest.mark.anyio
async def test_candidate_route_is_typed_complete_scoped_and_idempotent() -> None:
    repository = InMemoryCandidateRepository()
    app = create_app(
        token_verifier=FakeTokenVerifier(),
        workspace_repository=InMemoryWorkspaceRepository(),
        dataset_repository=ApprovedDatasetRepository(),  # type: ignore[arg-type]
        workflow_candidate_repository=repository,
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        first = await client.post(
            f"/api/v1/datasets/{DATASET_ID}/workflow-candidates/generate",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"scoring_id": str(SCORING_ID)},
        )
        repeated = await client.post(
            f"/api/v1/datasets/{DATASET_ID}/workflow-candidates/generate",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"scoring_id": str(SCORING_ID)},
        )
        denied = await client.post(
            f"/api/v1/datasets/{DATASET_ID}/workflow-candidates/generate",
            headers={"Authorization": "Bearer owner-b-token"},
            json={"scoring_id": str(SCORING_ID)},
        )

    assert first.status_code == 200
    assert repeated.json() == first.json()
    assert repository.save_count == 1
    assert denied.status_code == 404
    candidates = first.json()["candidates"]
    assert {item["treatment"] for item in candidates} == {
        WorkflowTreatment.AUTO_RESOLUTION_CANDIDATE.value,
        WorkflowTreatment.HUMAN_ONLY.value,
    }
    for candidate in candidates:
        assert candidate["reasons_for_automation"]
        assert candidate["reasons_against_automation"]
        assert candidate["steps"]
        assert all(
            {
                "input_fields",
                "output_fields",
                "required_evidence",
                "timeout_seconds",
                "on_error",
                "requires_human_approval",
            }
            <= step.keys()
            for step in candidate["steps"]
        )


@pytest.mark.anyio
async def test_invalid_provider_json_never_reaches_repository() -> None:
    repository = InMemoryCandidateRepository()
    app = create_app(
        token_verifier=FakeTokenVerifier(),
        workspace_repository=InMemoryWorkspaceRepository(),
        dataset_repository=ApprovedDatasetRepository(),  # type: ignore[arg-type]
        workflow_candidate_repository=repository,
        workflow_proposal_provider=MalformedProvider(),
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/api/v1/datasets/{DATASET_ID}/workflow-candidates/generate",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"scoring_id": str(SCORING_ID)},
        )

    assert response.status_code == 502
    assert response.json()["detail"] == "Workflow proposal failed schema validation"
    assert repository.save_count == 0
    assert repository.generations == {}


def _scoring() -> OpportunityScoringResponse:
    return OpportunityScoringResponse(
        scoring_id=SCORING_ID,
        analysis_id=ANALYSIS_ID,
        dataset_id=DATASET_ID,
        scoring_version="opportunity-scoring-v1",
        opportunities=(
            _opportunity(
                "60000000-0000-4000-8000-000000000006",
                "Product how to",
                score=0.82,
                evidence=0.95,
                consistency=0.86,
                mandatory=False,
            ),
            _opportunity(
                "70000000-0000-4000-8000-000000000007",
                "Suspected security issue",
                score=0.19,
                evidence=1.0,
                consistency=0.9,
                mandatory=True,
            ),
        ),
    )


def _opportunity(
    category_id: str,
    name: str,
    *,
    score: float,
    evidence: float,
    consistency: float,
    mandatory: bool,
    repeatability: float = 0.9,
) -> OpportunityScoreResponse:
    category_uuid = UUID(category_id)
    return OpportunityScoreResponse(
        opportunity_id=category_uuid,
        category_id=category_uuid,
        category_name=name,
        rank=1 if not mandatory else 2,
        score=score,
        mandatory_review=mandatory,
        risk_flags=("security",) if mandatory else (),
        components=(
            _component("evidence_coverage", evidence),
            _component("repeatability", repeatability),
            _component("resolution_consistency", consistency),
        ),
        explanation="Synthetic test opportunity.",
    )


def _component(key: str, score: float) -> OpportunityComponentResponse:
    return OpportunityComponentResponse(
        key=key,
        label=key.replace("_", " ").title(),
        score=score,
        weight=0.2,
        status="heuristic",
        formula="synthetic test component",
        sample_size=6,
    )
