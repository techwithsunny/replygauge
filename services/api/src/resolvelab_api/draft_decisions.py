"""Evidence-backed draft generation with deterministic safety decisions."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from threading import Lock
from typing import Annotated, Any, Literal, Protocol, cast
from uuid import NAMESPACE_URL, UUID, uuid5

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, ConfigDict, Field
from resolvelab_contracts import (
    EvidenceCitation,
    EvidenceSourceType,
    ModelDecision,
    ModelOutput,
    RiskFlag,
)

from .evidence import (
    CitationVerificationResponse,
    DraftClaim,
    EvidencePackResponse,
    EvidenceQuery,
    verify_citations,
)
from .model_gateway import (
    EvidenceItemInput,
    EvidenceReplyInput,
    GatewayRequest,
    MalformedModelOutput,
    ModelConsentMissing,
    ModelGateway,
    ModelOperation,
)
from .model_gateway.repository import GatewayRepository

DECISION_POLICY_VERSION = "1.1.0"
MANDATORY_REVIEW_RISKS = frozenset(
    {
        RiskFlag.SECURITY,
        RiskFlag.PRIVACY,
        RiskFlag.BILLING_DISPUTE,
        RiskFlag.REFUND,
        RiskFlag.LEGAL,
        RiskFlag.SAFETY,
        RiskFlag.ACCOUNT_OWNERSHIP,
        RiskFlag.IDENTITY,
        RiskFlag.SENSITIVE_DATA,
    }
)


class StrictDraftModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class DraftDecisionRequest(StrictDraftModel):
    category_id: UUID
    ticket_id: UUID | None = None


class ConfidenceComponentResponse(StrictDraftModel):
    key: Literal["retrieval_coverage", "answer_consistency", "validation_score", "risk_penalty"]
    label: str
    score: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
    explanation: str


class DraftDecisionResponse(StrictDraftModel):
    contract_version: Literal["1.0.0"] = "1.0.0"
    draft_decision_id: UUID
    dataset_id: UUID
    category_id: UUID
    ticket_id: UUID
    evidence_pack_id: UUID
    decision_policy_version: Literal["1.0.0", "1.1.0"] = "1.1.0"
    decision: ModelDecision
    draft: str | None
    citations: tuple[EvidenceCitation, ...]
    risk_flags: tuple[RiskFlag, ...]
    missing_information: tuple[str, ...]
    confidence_components: tuple[ConfidenceComponentResponse, ...]
    confidence_rubric_score: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
    minimum_confidence_score: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
    minimum_evidence_coverage: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
    reasons: tuple[str, ...]
    model_call_id: UUID
    earlier_model_call_ids: tuple[UUID, ...] = ()
    model_configuration_id: str
    prompt_version: str
    methodology_note: str = (
        "Confidence is a deterministic rubric over citation coverage, lexical support, schema "
        "validation, and policy risk. It is not model self-confidence or a calibrated probability."
    )


@dataclass(frozen=True, slots=True)
class DraftPolicyContext:
    run_id: UUID
    minimum_evidence_coverage: float
    minimum_confidence_score: float
    mandatory_review: bool
    risk_flags: tuple[RiskFlag, ...]
    approved_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class GeneratedDraft:
    output: ModelOutput
    model_call_id: UUID
    request_fingerprint: str
    model_configuration_id: str
    prompt_version: str


class DraftGenerator(Protocol):
    def generate(
        self,
        *,
        workspace_id: UUID,
        context: DraftPolicyContext,
        query: EvidenceQuery,
        evidence_pack: EvidencePackResponse,
        active_evidence: Mapping[str, str],
    ) -> GeneratedDraft: ...

    def close(self) -> None: ...


class GatewayDraftGenerator:
    """Typed adapter from draft generation to the governed model gateway."""

    def __init__(
        self,
        gateway: ModelGateway,
        repository: GatewayRepository,
        *,
        budget_limit_usd: float = 0,
        local_gateway: ModelGateway | None = None,
    ) -> None:
        self._gateway = gateway
        self._local_gateway = local_gateway
        self._repository = repository
        self._budget_limit_usd = budget_limit_usd

    def generate(
        self,
        *,
        workspace_id: UUID,
        context: DraftPolicyContext,
        query: EvidenceQuery,
        evidence_pack: EvidencePackResponse,
        active_evidence: Mapping[str, str],
    ) -> GeneratedDraft:
        items_by_id = {item.evidence_id: item for item in evidence_pack.items}
        request = GatewayRequest(
            workspace_id=workspace_id,
            run_id=context.run_id,
            activity_id=f"draft-held-out-{str(query.ticket_id)[:12]}",
            operation=ModelOperation.EVIDENCE_REPLY,
            input=EvidenceReplyInput(
                ticket_id=query.ticket_id,
                redacted_ticket=query.redacted_text,
                evidence=[
                    EvidenceItemInput(
                        evidence_id=evidence_id,
                        source_type=items_by_id[evidence_id].source_type,
                        redacted_content=content,
                    )
                    for evidence_id, content in active_evidence.items()
                ],
            ),
            dataset_id=evidence_pack.dataset_id,
            approved_at=context.approved_at,
            budget_limit_usd=self._budget_limit_usd,
        )
        try:
            result = self._gateway.execute(request)
        except ModelConsentMissing:
            if self._local_gateway is None:
                raise
            result = self._local_gateway.execute(request)
        if not isinstance(result.output, ModelOutput):
            raise RuntimeError("Evidence-reply operation returned an unexpected output type")
        # The limits of DraftClaim, which the citation check reads.
        if len(result.output.draft or "") > 2_000 or len(result.output.citations) > 20:
            raise MalformedModelOutput("Model draft is too long to check against its evidence")
        return GeneratedDraft(
            output=result.output,
            model_call_id=result.model_call_id,
            request_fingerprint=result.request_fingerprint,
            model_configuration_id=result.configuration_id,
            prompt_version=result.prompt_semantic_version,
        )

    def close(self) -> None:
        self._gateway.close()
        self._repository.close()


class DraftDecisionRepository(Protocol):
    def load_policy_context(
        self, *, workspace_id: UUID, dataset_id: UUID, category_id: UUID
    ) -> DraftPolicyContext | None: ...

    def save_decision(self, *, workspace_id: UUID, response: DraftDecisionResponse) -> None: ...

    def close(self) -> None: ...


class PostgresDraftDecisionRepository:
    def __init__(self, database_url: str) -> None:
        self._pool = cast(
            ConnectionPool[Connection[dict[str, Any]]],
            ConnectionPool(
                conninfo=database_url,
                kwargs={"autocommit": False, "row_factory": dict_row},
                min_size=0,
                max_size=5,
                name="resolvelab-api-draft-decisions",
                open=False,
            ),
        )
        self._open_lock = Lock()
        self._opened = False

    def _ensure_open(self) -> None:
        if self._opened:
            return
        with self._open_lock:
            if not self._opened:
                self._pool.open()
                self._opened = True

    def load_policy_context(
        self, *, workspace_id: UUID, dataset_id: UUID, category_id: UUID
    ) -> DraftPolicyContext | None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            row = connection.execute(
                """
                SELECT wc.run_id, wc.candidate_json, os.mandatory_review, os.risk_flags,
                       d.privacy_approved_at
                FROM application.workflow_candidates wc
                JOIN application.workflow_candidate_runs wr ON wr.id = wc.run_id
                JOIN application.opportunity_scores os
                  ON os.scoring_id = wr.scoring_id AND os.category_id = wc.category_id
                JOIN application.datasets d ON d.id = wc.dataset_id
                WHERE wc.workspace_id = %s AND wc.dataset_id = %s AND wc.category_id = %s
                  AND d.deleted_at IS NULL
                ORDER BY wc.created_at DESC, wc.id DESC
                LIMIT 1
                """,
                (workspace_id, dataset_id, category_id),
            ).fetchone()
        if row is None:
            return None
        candidate = dict(row["candidate_json"])
        thresholds = dict(candidate["thresholds"])
        return DraftPolicyContext(
            run_id=UUID(str(row["run_id"])),
            minimum_evidence_coverage=float(thresholds["minimum_evidence_coverage"]),
            minimum_confidence_score=float(thresholds["minimum_confidence_score"]),
            mandatory_review=bool(row["mandatory_review"]),
            risk_flags=tuple(RiskFlag(item) for item in row["risk_flags"]),
            approved_at=row["privacy_approved_at"],
        )

    def save_decision(self, *, workspace_id: UUID, response: DraftDecisionResponse) -> None:
        """Save the decision, or mark a repeated one as latest. Evaluation scores the latest."""
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            connection.execute(
                """
                INSERT INTO application.draft_decisions (
                  id, workspace_id, dataset_id, category_id, ticket_id, evidence_pack_id,
                  model_call_id, decision_policy_version, decision, result_json
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET created_at = EXCLUDED.created_at
                """,
                (
                    response.draft_decision_id,
                    workspace_id,
                    response.dataset_id,
                    response.category_id,
                    response.ticket_id,
                    response.evidence_pack_id,
                    response.model_call_id,
                    response.decision_policy_version,
                    response.decision.value,
                    Jsonb(response.model_dump(mode="json")),
                ),
            )

    @staticmethod
    def _set_workspace_context(connection: Connection[dict[str, Any]], workspace_id: UUID) -> None:
        connection.execute(
            "SELECT set_config('resolvelab.workspace_id', %s, true)", (str(workspace_id),)
        )

    def close(self) -> None:
        if self._opened:
            self._pool.close()


def build_draft_claims(output: ModelOutput) -> list[DraftClaim]:
    if output.draft is None:
        return []
    return [
        DraftClaim(
            claim_id="draft-response",
            text=output.draft,
            evidence_ids=list(dict.fromkeys(item.evidence_id for item in output.citations)),
        )
    ]


def decide_draft(
    *,
    dataset_id: UUID,
    category_id: UUID,
    query: EvidenceQuery,
    evidence_pack: EvidencePackResponse,
    context: DraftPolicyContext,
    generated: GeneratedDraft,
    active_evidence: Mapping[str, str],
) -> DraftDecisionResponse:
    claims = build_draft_claims(generated.output)
    verification = verify_citations(
        evidence_pack_id=evidence_pack.evidence_pack_id,
        claims=claims,
        active_evidence=active_evidence,
    )
    components = _confidence_components(
        claims=claims,
        verification=verification,
        context=context,
        provider_risks=generated.output.risk_flags,
    )
    component_scores = {item.key: item.score for item in components}
    rubric_score = round(
        max(
            0.0,
            min(
                1.0,
                component_scores["retrieval_coverage"] * 0.4
                + component_scores["answer_consistency"] * 0.3
                + component_scores["validation_score"] * 0.3
                - component_scores["risk_penalty"] * 0.5,
            ),
        ),
        4,
    )
    risks = tuple(sorted(set(context.risk_flags) | set(generated.output.risk_flags), key=str))
    mandatory = context.mandatory_review or bool(set(risks) & MANDATORY_REVIEW_RISKS)
    decision, reasons = _final_decision(
        provider_output=generated.output,
        verification=verification,
        mandatory_review=mandatory,
        retrieval_coverage=component_scores["retrieval_coverage"],
        rubric_score=rubric_score,
        context=context,
    )
    resolved_citations = _resolved_citations(generated.output, evidence_pack, active_evidence)
    safe_draft = generated.output.draft if decision is ModelDecision.DRAFT_READY else None
    missing_information = tuple(generated.output.missing_information)
    if decision is ModelDecision.INSUFFICIENT_EVIDENCE and not missing_information:
        missing_information = ("More approved evidence is required before drafting.",)
    identity = json.dumps(
        {
            "category_id": str(category_id),
            "dataset_id": str(dataset_id),
            "evidence_pack_id": str(evidence_pack.evidence_pack_id),
            "policy_version": DECISION_POLICY_VERSION,
            "request_fingerprint": generated.request_fingerprint,
            "ticket_id": str(query.ticket_id),
            "thresholds": [
                context.minimum_evidence_coverage,
                context.minimum_confidence_score,
            ],
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return DraftDecisionResponse(
        draft_decision_id=uuid5(NAMESPACE_URL, f"resolvelab:draft-decision:{identity}"),
        dataset_id=dataset_id,
        category_id=category_id,
        ticket_id=query.ticket_id,
        evidence_pack_id=evidence_pack.evidence_pack_id,
        decision=decision,
        draft=safe_draft,
        citations=resolved_citations if safe_draft is not None else (),
        risk_flags=risks,
        missing_information=missing_information,
        confidence_components=components,
        confidence_rubric_score=rubric_score,
        minimum_confidence_score=context.minimum_confidence_score,
        minimum_evidence_coverage=context.minimum_evidence_coverage,
        reasons=reasons,
        model_call_id=generated.model_call_id,
        model_configuration_id=generated.model_configuration_id,
        prompt_version=generated.prompt_version,
    )


def _confidence_components(
    *,
    claims: list[DraftClaim],
    verification: CitationVerificationResponse,
    context: DraftPolicyContext,
    provider_risks: list[RiskFlag],
) -> tuple[ConfidenceComponentResponse, ...]:
    factual_count = len(claims)
    supported_count = sum(item.status == "supported" for item in verification.claims)
    retrieval = supported_count / factual_count if factual_count else 0.0
    consistency = (
        sum(item.lexical_support for item in verification.claims) / factual_count
        if factual_count
        else 0.0
    )
    validation = 1.0 if factual_count and verification.supported else 0.0
    risks = set(context.risk_flags) | set(provider_risks)
    risk_penalty = 1.0 if context.mandatory_review or risks & MANDATORY_REVIEW_RISKS else 0.0
    return (
        ConfidenceComponentResponse(
            key="retrieval_coverage",
            label="Citation coverage",
            score=round(retrieval, 4),
            explanation="Supported factual claims divided by all factual claims.",
        ),
        ConfidenceComponentResponse(
            key="answer_consistency",
            label="Evidence consistency",
            score=round(consistency, 4),
            explanation="Deterministic lexical support across the cited train evidence.",
        ),
        ConfidenceComponentResponse(
            key="validation_score",
            label="Validation result",
            score=validation,
            explanation="One only when every factual claim has valid, active support.",
        ),
        ConfidenceComponentResponse(
            key="risk_penalty",
            label="Mandatory-risk penalty",
            score=risk_penalty,
            explanation="One when policy requires human review; zero otherwise.",
        ),
    )


def _final_decision(
    *,
    provider_output: ModelOutput,
    verification: CitationVerificationResponse,
    mandatory_review: bool,
    retrieval_coverage: float,
    rubric_score: float,
    context: DraftPolicyContext,
) -> tuple[ModelDecision, tuple[str, ...]]:
    if mandatory_review:
        return ModelDecision.NEEDS_HUMAN_REVIEW, (
            "Mandatory-review policy overrides the draft and rubric score.",
        )
    if (
        provider_output.draft is None
        and provider_output.decision is ModelDecision.NEEDS_HUMAN_REVIEW
    ):
        return ModelDecision.NEEDS_HUMAN_REVIEW, ("The typed generator requested human review.",)
    if (
        provider_output.draft is None
        or provider_output.decision is ModelDecision.INSUFFICIENT_EVIDENCE
    ):
        return ModelDecision.INSUFFICIENT_EVIDENCE, (
            "The available evidence is insufficient to construct a supported draft.",
        )
    if not verification.supported:
        return ModelDecision.NEEDS_HUMAN_REVIEW, (
            "The draft abstained because at least one factual statement lacks active support.",
        )
    if provider_output.decision is ModelDecision.NEEDS_HUMAN_REVIEW:
        return ModelDecision.NEEDS_HUMAN_REVIEW, ("The typed generator requested human review.",)
    if retrieval_coverage < context.minimum_evidence_coverage:
        return ModelDecision.NEEDS_HUMAN_REVIEW, (
            "Citation coverage is below the workflow evidence threshold.",
        )
    if rubric_score < context.minimum_confidence_score:
        return ModelDecision.NEEDS_HUMAN_REVIEW, (
            "The measurable confidence rubric is below the workflow threshold.",
        )
    return ModelDecision.DRAFT_READY, (
        "All factual claims have active support and the policy thresholds pass.",
    )


def _resolved_citations(
    output: ModelOutput,
    evidence_pack: EvidencePackResponse,
    active_evidence: Mapping[str, str],
) -> tuple[EvidenceCitation, ...]:
    items = {item.evidence_id: item for item in evidence_pack.items}
    citations: list[EvidenceCitation] = []
    seen: set[str] = set()
    for citation in output.citations:
        if citation.evidence_id in seen or citation.evidence_id not in active_evidence:
            continue
        item = items.get(citation.evidence_id)
        if item is None:
            continue
        seen.add(citation.evidence_id)
        citations.append(
            EvidenceCitation(
                contract_version="1.0.0",
                evidence_id=item.evidence_id,
                source_type=EvidenceSourceType(item.source_type),
                source_id=item.source_id,
                redacted_excerpt=item.redacted_excerpt,
                claim_ids=list(citation.claim_ids),
            )
        )
    return tuple(citations)
