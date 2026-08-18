"""Train-only evidence retrieval and citation verification tests."""

from datetime import UTC, datetime
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from resolvelab_api.auth import AuthenticatedSubject, InvalidAccessToken
from resolvelab_api.datasets import UploadDataset
from resolvelab_api.evidence import (
    DraftClaim,
    EvidencePackResponse,
    EvidenceQuery,
    EvidenceSource,
    retrieve_evidence,
    verify_citations,
)
from resolvelab_api.main import create_app
from resolvelab_api.workspaces import WorkspaceResponse

WORKSPACE_A = UUID("10000000-0000-4000-8000-000000000001")
WORKSPACE_B = UUID("20000000-0000-4000-8000-000000000002")
DATASET_ID = UUID("30000000-0000-4000-8000-000000000003")
CATEGORY_ID = UUID("40000000-0000-4000-8000-000000000004")
QUERY_TICKET_ID = UUID("50000000-0000-4000-8000-000000000005")


def sources() -> tuple[EvidenceSource, ...]:
    return (
        EvidenceSource(
            source_type="redacted_ticket",
            source_id_hash="a" * 64,
            redacted_content=(
                "Use the documented password reset link, then confirm the synthetic user "
                "can sign in."
            ),
        ),
        EvidenceSource(
            source_type="redacted_ticket",
            source_id_hash="b" * 64,
            redacted_content="Resave the connector scope and run the example connection test.",
        ),
        EvidenceSource(
            source_type="knowledge_item",
            source_id_hash="c" * 64,
            redacted_content="Approved knowledge reference: kb-password-reset-v1",
        ),
    )


def query() -> EvidenceQuery:
    return EvidenceQuery(
        ticket_id=QUERY_TICKET_ID,
        redacted_text="The synthetic user needs a password reset link to sign in.",
    )


def test_evidence_ids_and_ranking_are_stable_across_source_order() -> None:
    first, first_sources = retrieve_evidence(
        dataset_id=DATASET_ID,
        category_id=CATEGORY_ID,
        query=query(),
        sources=sources(),
        limit=3,
    )
    second, second_sources = retrieve_evidence(
        dataset_id=DATASET_ID,
        category_id=CATEGORY_ID,
        query=query(),
        sources=tuple(reversed(sources())),
        limit=3,
    )

    assert first == second
    assert first_sources == second_sources
    assert all(item.evidence_id.startswith("ev_") for item in first.items)
    assert all(item.source_id.startswith("src_") for item in first.items)
    assert [item.rank for item in first.items] == [1, 2, 3]
    assert first.items[0].relevance_score >= first.items[1].relevance_score
    assert "train tickets" in first.methodology_note


def test_claim_verifier_flags_unsupported_deleted_and_out_of_scope_citations() -> None:
    pack, selected = retrieve_evidence(
        dataset_id=DATASET_ID,
        category_id=CATEGORY_ID,
        query=query(),
        sources=sources(),
        limit=3,
    )
    password_item = next(
        item
        for item in pack.items
        if "password reset" in selected[item.evidence_id].redacted_content
    )
    invalid_id = "ev_" + "f" * 32
    result = verify_citations(
        evidence_pack_id=pack.evidence_pack_id,
        claims=[
            DraftClaim(
                claim_id="supported",
                text="Use the documented password reset link so the user can sign in.",
                evidence_ids=[password_item.evidence_id],
            ),
            DraftClaim(
                claim_id="unsupported",
                text="A refund of five hundred dollars has already been issued.",
                evidence_ids=[password_item.evidence_id],
            ),
            DraftClaim(
                claim_id="deleted",
                text="Use a deleted source.",
                evidence_ids=[invalid_id],
            ),
            DraftClaim(
                claim_id="clarify",
                text="Could you confirm which synthetic workspace is affected?",
                proposed_clarification=True,
            ),
        ],
        active_evidence={
            item.evidence_id: selected[item.evidence_id].redacted_content for item in pack.items
        },
    )

    statuses = {item.claim_id: item.status for item in result.claims}
    assert statuses == {
        "supported": "supported",
        "unsupported": "unsupported",
        "deleted": "invalid_evidence",
        "clarify": "proposed_clarification",
    }
    assert result.supported is False
    assert result.unsupported_claim_ids == ("unsupported", "deleted")
    assert result.invalid_evidence_ids == (invalid_id,)


class FakeTokenVerifier:
    def verify(self, token: str) -> AuthenticatedSubject:
        if token not in {"owner-a-token", "owner-b-token"}:
            raise InvalidAccessToken
        return AuthenticatedSubject(subject=token.removesuffix("-token"))


class InMemoryWorkspaceRepository:
    def ensure_for_owner(self, owner_user_id: str) -> WorkspaceResponse:
        return WorkspaceResponse(
            workspace_id=WORKSPACE_A if owner_user_id == "owner-a" else WORKSPACE_B,
            name="ResolveLab workspace",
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
            name="Synthetic evidence fixture",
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
        self.active: dict[UUID, dict[str, str]] = {}
        self.save_count = 0

    def load_retrieval_inputs(
        self,
        *,
        workspace_id: UUID,
        dataset_id: UUID,
        category_id: UUID,
        ticket_id: UUID,
    ) -> tuple[EvidenceQuery | None, tuple[EvidenceSource, ...]]:
        if (
            workspace_id != WORKSPACE_A
            or dataset_id != DATASET_ID
            or category_id != CATEGORY_ID
            or ticket_id != QUERY_TICKET_ID
        ):
            return None, ()
        return query(), sources()

    def get_pack(
        self, *, workspace_id: UUID, evidence_pack_id: UUID
    ) -> EvidencePackResponse | None:
        return self.packs.get(evidence_pack_id) if workspace_id == WORKSPACE_A else None

    def save_pack(self, *, workspace_id: UUID, sources, response: EvidencePackResponse) -> None:  # type: ignore[no-untyped-def]
        assert workspace_id == WORKSPACE_A
        self.packs[response.evidence_pack_id] = response
        self.active[response.evidence_pack_id] = {
            item.evidence_id: sources[item.evidence_id].redacted_content for item in response.items
        }
        self.save_count += 1

    def load_active_evidence(
        self, *, workspace_id: UUID, dataset_id: UUID, evidence_pack_id: UUID
    ) -> dict[str, str] | None:
        if workspace_id != WORKSPACE_A or dataset_id != DATASET_ID:
            return None
        return self.active.get(evidence_pack_id)

    def close(self) -> None:
        pass


@pytest.mark.anyio
async def test_evidence_routes_are_scoped_idempotent_and_verify_claims() -> None:
    repository = InMemoryEvidenceRepository()
    app = create_app(
        token_verifier=FakeTokenVerifier(),
        workspace_repository=InMemoryWorkspaceRepository(),
        dataset_repository=ApprovedDatasetRepository(),  # type: ignore[arg-type]
        evidence_repository=repository,
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        first = await client.post(
            f"/api/v1/datasets/{DATASET_ID}/evidence/retrieve",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"category_id": str(CATEGORY_ID), "ticket_id": str(QUERY_TICKET_ID)},
        )
        repeated = await client.post(
            f"/api/v1/datasets/{DATASET_ID}/evidence/retrieve",
            headers={"Authorization": "Bearer owner-a-token"},
            json={"category_id": str(CATEGORY_ID), "ticket_id": str(QUERY_TICKET_ID)},
        )
        denied = await client.post(
            f"/api/v1/datasets/{DATASET_ID}/evidence/retrieve",
            headers={"Authorization": "Bearer owner-b-token"},
            json={"category_id": str(CATEGORY_ID), "ticket_id": str(QUERY_TICKET_ID)},
        )
        payload = first.json()
        evidence_id = payload["items"][0]["evidence_id"]
        verified = await client.post(
            f"/api/v1/datasets/{DATASET_ID}/evidence/verify-citations",
            headers={"Authorization": "Bearer owner-a-token"},
            json={
                "evidence_pack_id": payload["evidence_pack_id"],
                "claims": [
                    {
                        "claim_id": "reset-guidance",
                        "text": "Use the password reset link so the user can sign in.",
                        "evidence_ids": [evidence_id],
                    }
                ],
            },
        )
        repository.active[UUID(payload["evidence_pack_id"])].pop(evidence_id)
        deleted_evidence = await client.post(
            f"/api/v1/datasets/{DATASET_ID}/evidence/verify-citations",
            headers={"Authorization": "Bearer owner-a-token"},
            json={
                "evidence_pack_id": payload["evidence_pack_id"],
                "claims": [
                    {
                        "claim_id": "stale-citation",
                        "text": "Use the password reset link.",
                        "evidence_ids": [evidence_id],
                    }
                ],
            },
        )

    assert first.status_code == 200
    assert repeated.json() == payload
    assert repository.save_count == 1
    assert denied.status_code == 404
    assert verified.status_code == 200
    assert verified.json()["supported"] is True
    assert verified.json()["claims"][0]["status"] == "supported"
    assert deleted_evidence.status_code == 200
    assert deleted_evidence.json()["supported"] is False
    assert deleted_evidence.json()["claims"][0]["status"] == "invalid_evidence"
