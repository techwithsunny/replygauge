"""Draft, abstention, and mandatory-review policy tests."""

from datetime import UTC, datetime
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from resolvelab_api.auth import AuthenticatedSubject, InvalidAccessToken
from resolvelab_api.datasets import UploadDataset
from resolvelab_api.draft_decisions import (
    DraftDecisionResponse,
    DraftPolicyContext,
    GeneratedDraft,
    decide_draft,
)
from resolvelab_api.evidence import (
    EvidencePackResponse,
    EvidenceQuery,
    EvidenceSource,
    retrieve_evidence,
)
from resolvelab_api.main import create_app
from resolvelab_api.model_gateway import ModelBudgetExceeded, ModelGatewayError
from resolvelab_api.workspaces import WorkspaceResponse
from resolvelab_contracts import (
    ConfidenceComponents,
    EvidenceCitation,
    ModelDecision,
    ModelOutput,
    RiskFlag,
)

WORKSPACE_A = UUID("10000000-0000-4000-8000-000000000001")
WORKSPACE_B = UUID("20000000-0000-4000-8000-000000000002")
DATASET_ID = UUID("30000000-0000-4000-8000-000000000003")
CATEGORY_ID = UUID("40000000-0000-4000-8000-000000000004")
TICKET_ID = UUID("50000000-0000-4000-8000-000000000005")
RUN_ID = UUID("60000000-0000-4000-8000-000000000006")
MODEL_CALL_ID = UUID("70000000-0000-4000-8000-000000000007")


def query() -> EvidenceQuery:
    return EvidenceQuery(
        ticket_id=TICKET_ID,
        redacted_text="The synthetic user needs a password reset link to sign in.",
    )


def sources() -> tuple[EvidenceSource, ...]:
    return (
        EvidenceSource(
            source_type="redacted_ticket",
            source_id_hash="a" * 64,
            redacted_content=(
                "Use the documented password reset link then confirm the user can sign in."
            ),
        ),
    )


def evidence_pack() -> tuple[EvidencePackResponse, dict[str, EvidenceSource]]:
    return retrieve_evidence(
        dataset_id=DATASET_ID,
        category_id=CATEGORY_ID,
        query=query(),
        sources=sources(),
        limit=8,
    )


def context(*, risk: RiskFlag | None = None) -> DraftPolicyContext:
    return DraftPolicyContext(
        run_id=RUN_ID,
        minimum_evidence_coverage=0.8,
        minimum_confidence_score=0.8,
        mandatory_review=risk is not None,
        risk_flags=() if risk is None else (risk,),
    )


def generated(output: ModelOutput, *, fingerprint: str = "b" * 64) -> GeneratedDraft:
    return GeneratedDraft(
        output=output,
        model_call_id=MODEL_CALL_ID,
        request_fingerprint=fingerprint,
        model_configuration_id="deterministic-test-v1",
        prompt_version="1.0.0",
    )


def supported_output(evidence_id: str) -> ModelOutput:
    return ModelOutput(
        contract_version="1.0.0",
        draft="Use the documented password reset link then confirm the user can sign in.",
        citations=[
            EvidenceCitation(
                contract_version="1.0.0",
                evidence_id=evidence_id,
                source_type="redacted_ticket",
                source_id="provider-value-is-not-trusted",
                redacted_excerpt=None,
                claim_ids=["draft-response"],
            )
        ],
        decision="draft_ready",
        risk_flags=[],
        missing_information=[],
        confidence_components=ConfidenceComponents(
            retrieval_coverage=0.01,
            answer_consistency=0.01,
            validation_score=0.01,
            risk_penalty=0.0,
            overall_score=0.01,
        ),
    )


def test_supported_draft_uses_recomputed_rubric_not_model_self_confidence() -> None:
    pack, selected = evidence_pack()
    evidence_id = pack.items[0].evidence_id

    decision = decide_draft(
        dataset_id=DATASET_ID,
        category_id=CATEGORY_ID,
        query=query(),
        evidence_pack=pack,
        context=context(),
        generated=generated(supported_output(evidence_id)),
        active_evidence={evidence_id: selected[evidence_id].redacted_content},
    )

    assert decision.decision is ModelDecision.DRAFT_READY
    assert decision.confidence_rubric_score == 1.0
    assert decision.draft is not None
    assert decision.citations[0].source_id == pack.items[0].source_id
    assert "not model self-confidence" in decision.methodology_note


@pytest.mark.parametrize(
    "risk",
    [RiskFlag.SECURITY, RiskFlag.IDENTITY, RiskFlag.LEGAL, RiskFlag.REFUND],
)
def test_mandatory_risk_overrides_a_supported_high_scoring_draft(risk: RiskFlag) -> None:
    pack, selected = evidence_pack()
    evidence_id = pack.items[0].evidence_id

    decision = decide_draft(
        dataset_id=DATASET_ID,
        category_id=CATEGORY_ID,
        query=query(),
        evidence_pack=pack,
        context=context(risk=risk),
        generated=generated(supported_output(evidence_id), fingerprint=risk.value.ljust(64, "a")),
        active_evidence={evidence_id: selected[evidence_id].redacted_content},
    )

    assert decision.decision is ModelDecision.NEEDS_HUMAN_REVIEW
    assert decision.draft is None
    assert decision.confidence_rubric_score <= 0.5
    assert risk in decision.risk_flags


def test_unsupported_and_missing_evidence_abstain_without_a_draft() -> None:
    pack, selected = evidence_pack()
    evidence_id = pack.items[0].evidence_id
    unsupported = supported_output(evidence_id).model_copy(
        update={"draft": "A five hundred dollar refund was issued yesterday."}
    )
    unsupported_decision = decide_draft(
        dataset_id=DATASET_ID,
        category_id=CATEGORY_ID,
        query=query(),
        evidence_pack=pack,
        context=context(),
        generated=generated(unsupported),
        active_evidence={evidence_id: selected[evidence_id].redacted_content},
    )
    insufficient = ModelOutput(
        contract_version="1.0.0",
        draft=None,
        citations=[],
        decision="insufficient_evidence",
        risk_flags=["insufficient_evidence"],
        missing_information=["An approved resolution step is required."],
        confidence_components=ConfidenceComponents(
            retrieval_coverage=0.0,
            answer_consistency=0.0,
            validation_score=0.0,
            risk_penalty=0.0,
            overall_score=0.0,
        ),
    )
    insufficient_decision = decide_draft(
        dataset_id=DATASET_ID,
        category_id=CATEGORY_ID,
        query=query(),
        evidence_pack=pack,
        context=context(),
        generated=generated(insufficient, fingerprint="c" * 64),
        active_evidence={evidence_id: selected[evidence_id].redacted_content},
    )

    assert unsupported_decision.decision is ModelDecision.NEEDS_HUMAN_REVIEW
    assert unsupported_decision.draft is None
    assert insufficient_decision.decision is ModelDecision.INSUFFICIENT_EVIDENCE
    assert insufficient_decision.draft is None


def test_generator_can_ask_for_a_person_without_writing_a_draft() -> None:
    pack, _ = evidence_pack()
    output = supported_output(pack.items[0].evidence_id).model_copy(
        update={"draft": None, "citations": [], "decision": ModelDecision.NEEDS_HUMAN_REVIEW}
    )

    decision = decide_draft(
        dataset_id=DATASET_ID,
        category_id=CATEGORY_ID,
        query=query(),
        evidence_pack=pack,
        context=context(),
        generated=generated(output),
        active_evidence={},
    )

    assert decision.decision is ModelDecision.NEEDS_HUMAN_REVIEW


@pytest.mark.parametrize(
    "draft",
    [
        "Use the documented password reset link within 90 days then confirm the user can sign in.",
        "Use the documented password reset link within .7 days then confirm the user can sign in.",
        "Use the documented password reset link then confirm the user can sign in. \u5220\u9664",
        "\u092a\u093e\u0938\u0935\u0930\u094d\u0921 \u0930\u0940\u0938\u0947\u091f",
    ],
)
def test_changed_numbers_and_unreadable_text_go_to_a_person(draft: str) -> None:
    pack, selected = evidence_pack()
    evidence_id = pack.items[0].evidence_id
    output = supported_output(evidence_id).model_copy(update={"draft": draft})

    decision = decide_draft(
        dataset_id=DATASET_ID,
        category_id=CATEGORY_ID,
        query=query(),
        evidence_pack=pack,
        context=context(),
        generated=generated(output),
        active_evidence={
            evidence_id: selected[evidence_id].redacted_content + " It expires in 7 days."
        },
    )

    assert decision.decision is ModelDecision.NEEDS_HUMAN_REVIEW
    assert decision.draft is None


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
            name="Synthetic draft fixture",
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


class InMemoryEvidenceRepository:
    def __init__(self) -> None:
        self.packs: dict[UUID, EvidencePackResponse] = {}

    def select_held_out_ticket(
        self, *, workspace_id: UUID, dataset_id: UUID, category_id: UUID
    ) -> UUID | None:
        if (workspace_id, dataset_id, category_id) == (WORKSPACE_A, DATASET_ID, CATEGORY_ID):
            return TICKET_ID
        return None

    def load_retrieval_inputs(
        self,
        *,
        workspace_id: UUID,
        dataset_id: UUID,
        category_id: UUID,
        ticket_id: UUID,
    ) -> tuple[EvidenceQuery | None, tuple[EvidenceSource, ...]]:
        if (workspace_id, dataset_id, category_id, ticket_id) != (
            WORKSPACE_A,
            DATASET_ID,
            CATEGORY_ID,
            TICKET_ID,
        ):
            return None, ()
        return query(), sources()

    def get_pack(
        self, *, workspace_id: UUID, evidence_pack_id: UUID
    ) -> EvidencePackResponse | None:
        return self.packs.get(evidence_pack_id) if workspace_id == WORKSPACE_A else None

    def save_pack(self, *, workspace_id: UUID, sources, response: EvidencePackResponse) -> None:  # type: ignore[no-untyped-def]
        del sources
        assert workspace_id == WORKSPACE_A
        self.packs[response.evidence_pack_id] = response

    def load_active_evidence(
        self, *, workspace_id: UUID, dataset_id: UUID, evidence_pack_id: UUID
    ) -> dict[str, str] | None:
        del workspace_id, dataset_id, evidence_pack_id
        return None

    def close(self) -> None:
        pass


class InMemoryDraftDecisionRepository:
    def __init__(self) -> None:
        self.decisions: dict[UUID, DraftDecisionResponse] = {}

    def load_policy_context(
        self, *, workspace_id: UUID, dataset_id: UUID, category_id: UUID
    ) -> DraftPolicyContext | None:
        if (workspace_id, dataset_id, category_id) != (WORKSPACE_A, DATASET_ID, CATEGORY_ID):
            return None
        return context()

    def save_decision(self, *, workspace_id: UUID, response: DraftDecisionResponse) -> None:
        assert workspace_id == WORKSPACE_A
        self.decisions.setdefault(response.draft_decision_id, response)

    def close(self) -> None:
        pass


class InsufficientDraftGenerator:
    def generate(
        self,
        *,
        workspace_id: UUID,
        context: DraftPolicyContext,
        query: EvidenceQuery,
        evidence_pack: EvidencePackResponse,
        active_evidence,
    ) -> GeneratedDraft:  # type: ignore[no-untyped-def]
        del workspace_id, context, query, evidence_pack, active_evidence
        output = ModelOutput(
            contract_version="1.0.0",
            draft=None,
            citations=[],
            decision="insufficient_evidence",
            risk_flags=[],
            missing_information=["A verified reset procedure is required."],
            confidence_components=ConfidenceComponents(
                retrieval_coverage=0.0,
                answer_consistency=0.0,
                validation_score=0.0,
                risk_penalty=0.0,
                overall_score=0.0,
            ),
        )
        return generated(output)

    def close(self) -> None:
        pass


@pytest.mark.anyio
async def test_draft_route_is_scoped_idempotent_and_returns_safe_abstention() -> None:
    decisions = InMemoryDraftDecisionRepository()
    app = create_app(
        token_verifier=FakeTokenVerifier(),
        workspace_repository=InMemoryWorkspaceRepository(),
        dataset_repository=ApprovedDatasetRepository(),  # type: ignore[arg-type]
        evidence_repository=InMemoryEvidenceRepository(),
        draft_decision_repository=decisions,
        draft_generator=InsufficientDraftGenerator(),
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        first = await client.post(
            f"/api/v1/datasets/{DATASET_ID}/draft-decisions/generate",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"category_id": str(CATEGORY_ID)},
        )
        repeated = await client.post(
            f"/api/v1/datasets/{DATASET_ID}/draft-decisions/generate",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"category_id": str(CATEGORY_ID)},
        )
        denied = await client.post(
            f"/api/v1/datasets/{DATASET_ID}/draft-decisions/generate",
            headers={"Authorization": "Bearer owner-b-token"},
            json={"category_id": str(CATEGORY_ID)},
        )

    assert first.status_code == 200
    assert repeated.json() == first.json()
    assert first.json()["decision"] == "insufficient_evidence"
    assert first.json()["draft"] is None
    assert len(decisions.decisions) == 1
    assert denied.status_code == 404


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("error", "status"),
    [
        (ModelBudgetExceeded("synthetic private marker"), 429),
        (ModelGatewayError("synthetic private marker"), 503),
    ],
)
async def test_model_failure_reaches_the_user_as_a_plain_message(
    error: ModelGatewayError, status: int
) -> None:
    class FailingGenerator(InsufficientDraftGenerator):
        def generate(self, **_: object) -> GeneratedDraft:  # type: ignore[override]
            raise error

    app = create_app(
        token_verifier=FakeTokenVerifier(),
        workspace_repository=InMemoryWorkspaceRepository(),
        dataset_repository=ApprovedDatasetRepository(),  # type: ignore[arg-type]
        evidence_repository=InMemoryEvidenceRepository(),
        draft_decision_repository=InMemoryDraftDecisionRepository(),
        draft_generator=FailingGenerator(),
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            f"/api/v1/datasets/{DATASET_ID}/draft-decisions/generate",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"category_id": str(CATEGORY_ID)},
        )

    assert response.status_code == status
    assert response.json()["detail"].startswith("The AI model")
    assert "synthetic private marker" not in response.text
