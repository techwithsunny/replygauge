"""Typed workflow-candidate generation and workspace-scoped persistence."""

from __future__ import annotations

import json
from threading import Lock
from typing import Any, Literal, Protocol, cast
from uuid import NAMESPACE_URL, UUID, uuid5

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, ConfigDict
from resolvelab_contracts import (
    EvidenceSourceType,
    RiskFlag,
    WorkflowCandidate,
    WorkflowErrorPath,
    WorkflowStep,
    WorkflowThresholds,
    WorkflowTreatment,
)

from .opportunities import OpportunityScoreResponse, OpportunityScoringResponse

GENERATOR_VERSION = "1.0.0"


class InvalidWorkflowCandidate(ValueError):
    """Raised when a proposal provider returns a non-conforming candidate."""


class WorkflowCandidateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    scoring_id: UUID


class WorkflowCandidateResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    contract_version: Literal["1.0.0"] = "1.0.0"
    generation_id: UUID
    dataset_id: UUID
    scoring_id: UUID
    generator_version: str
    candidates: tuple[WorkflowCandidate, ...]
    methodology_note: str = (
        "Candidates are deterministic design recommendations derived from train-only opportunity "
        "evidence. They do not execute support actions or establish production quality."
    )


class WorkflowProposalProvider(Protocol):
    """Provider-neutral boundary; implementations return untrusted JSON."""

    def propose(self, *, run_id: UUID, opportunity: OpportunityScoreResponse) -> str: ...


class DeterministicWorkflowProposalProvider:
    """Account-free baseline that exercises the same strict JSON boundary as a model."""

    def propose(self, *, run_id: UUID, opportunity: OpportunityScoreResponse) -> str:
        treatment = _treatment(opportunity)
        evidence_coverage = _component(opportunity, "evidence_coverage")
        risk_flags = [RiskFlag(flag) for flag in opportunity.risk_flags]
        candidate = WorkflowCandidate(
            contract_version="1.0.0",
            workflow_candidate_id=str(
                uuid5(
                    NAMESPACE_URL,
                    f"resolvelab:{run_id}:{opportunity.category_id}:{GENERATOR_VERSION}",
                )
            ),
            run_id=str(run_id),
            category_id=str(opportunity.category_id),
            version=GENERATOR_VERSION,
            treatment=treatment,
            summary=_summary(opportunity, treatment),
            reasons_for_automation=_reasons_for(opportunity, evidence_coverage),
            reasons_against_automation=_reasons_against(opportunity, evidence_coverage),
            risk_flags=risk_flags,
            thresholds=WorkflowThresholds(
                minimum_evidence_coverage=_minimum_evidence(treatment),
                minimum_confidence_score=_minimum_confidence(treatment),
            ),
            steps=_steps(treatment),
        )
        return candidate.model_dump_json()


class WorkflowCandidateRepository(Protocol):
    def get_scoring(
        self, *, workspace_id: UUID, dataset_id: UUID, scoring_id: UUID
    ) -> OpportunityScoringResponse | None: ...

    def get_generation(
        self, *, workspace_id: UUID, generation_id: UUID
    ) -> WorkflowCandidateResponse | None: ...

    def save_generation(
        self, *, workspace_id: UUID, response: WorkflowCandidateResponse
    ) -> None: ...

    def close(self) -> None: ...


class PostgresWorkflowCandidateRepository:
    def __init__(self, database_url: str) -> None:
        self._pool = cast(
            ConnectionPool[Connection[dict[str, Any]]],
            ConnectionPool(
                conninfo=database_url,
                kwargs={"autocommit": False, "row_factory": dict_row},
                min_size=0,
                max_size=5,
                name="resolvelab-api-workflow-candidates",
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

    def get_scoring(
        self, *, workspace_id: UUID, dataset_id: UUID, scoring_id: UUID
    ) -> OpportunityScoringResponse | None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            row = connection.execute(
                """
                SELECT result_json
                FROM application.opportunity_scoring_runs
                WHERE workspace_id = %s AND dataset_id = %s AND id = %s
                """,
                (workspace_id, dataset_id, scoring_id),
            ).fetchone()
        return (
            None if row is None else OpportunityScoringResponse.model_validate(row["result_json"])
        )

    def get_generation(
        self, *, workspace_id: UUID, generation_id: UUID
    ) -> WorkflowCandidateResponse | None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            row = connection.execute(
                """
                SELECT result_json
                FROM application.workflow_candidate_runs
                WHERE workspace_id = %s AND id = %s
                """,
                (workspace_id, generation_id),
            ).fetchone()
        return None if row is None else WorkflowCandidateResponse.model_validate(row["result_json"])

    def save_generation(self, *, workspace_id: UUID, response: WorkflowCandidateResponse) -> None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            connection.execute(
                """
                INSERT INTO application.workflow_candidate_runs (
                  id, workspace_id, dataset_id, scoring_id, generator_version, result_json
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET result_json = EXCLUDED.result_json
                """,
                (
                    response.generation_id,
                    workspace_id,
                    response.dataset_id,
                    response.scoring_id,
                    response.generator_version,
                    Jsonb(response.model_dump(mode="json")),
                ),
            )
            with connection.cursor() as cursor:
                cursor.executemany(
                    """
                    INSERT INTO application.workflow_candidates (
                      id, workspace_id, dataset_id, run_id, category_id, version,
                      treatment, candidate_json
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET candidate_json = EXCLUDED.candidate_json
                    """,
                    (
                        (
                            UUID(candidate.workflow_candidate_id),
                            workspace_id,
                            response.dataset_id,
                            response.generation_id,
                            UUID(candidate.category_id),
                            candidate.version,
                            candidate.treatment.value,
                            Jsonb(candidate.model_dump(mode="json")),
                        )
                        for candidate in response.candidates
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


def generate_candidates(
    *,
    scoring: OpportunityScoringResponse,
    provider: WorkflowProposalProvider,
) -> WorkflowCandidateResponse:
    generation_id = candidate_generation_id(scoring.scoring_id)
    candidates: list[WorkflowCandidate] = []
    for opportunity in scoring.opportunities:
        raw_candidate = provider.propose(run_id=generation_id, opportunity=opportunity)
        try:
            candidate = WorkflowCandidate.model_validate_json(raw_candidate)
        except (ValueError, json.JSONDecodeError) as error:
            raise InvalidWorkflowCandidate(
                "Proposal provider returned invalid candidate JSON"
            ) from error
        if (
            candidate.run_id != str(generation_id)
            or candidate.category_id != str(opportunity.category_id)
            or candidate.version != GENERATOR_VERSION
        ):
            raise InvalidWorkflowCandidate(
                "Proposal provider returned mismatched candidate identity"
            )
        candidates.append(candidate)
    return WorkflowCandidateResponse(
        generation_id=generation_id,
        dataset_id=scoring.dataset_id,
        scoring_id=scoring.scoring_id,
        generator_version=GENERATOR_VERSION,
        candidates=tuple(candidates),
    )


def candidate_generation_id(scoring_id: UUID) -> UUID:
    return uuid5(
        NAMESPACE_URL,
        f"resolvelab:workflow-candidates:{scoring_id}:{GENERATOR_VERSION}",
    )


def _component(opportunity: OpportunityScoreResponse, key: str) -> float:
    return next(
        (component.score for component in opportunity.components if component.key == key), 0
    )


def _treatment(opportunity: OpportunityScoreResponse) -> WorkflowTreatment:
    evidence = _component(opportunity, "evidence_coverage")
    repeatability = _component(opportunity, "repeatability")
    consistency = _component(opportunity, "resolution_consistency")
    if opportunity.mandatory_review:
        return WorkflowTreatment.HUMAN_ONLY
    if evidence < 0.5:
        return WorkflowTreatment.ENRICHMENT
    if repeatability < 0.5:
        return WorkflowTreatment.ROUTING
    if opportunity.score >= 0.75 and evidence >= 0.8 and consistency >= 0.7:
        return WorkflowTreatment.AUTO_RESOLUTION_CANDIDATE
    if opportunity.score >= 0.5:
        return WorkflowTreatment.DRAFT_REPLY
    return WorkflowTreatment.ROUTING


def _summary(opportunity: OpportunityScoreResponse, treatment: WorkflowTreatment) -> str:
    labels = {
        WorkflowTreatment.ROUTING: "Route to the appropriate support queue with a human fallback.",
        WorkflowTreatment.ENRICHMENT: "Collect missing evidence before a person reviews the case.",
        WorkflowTreatment.DRAFT_REPLY: "Prepare an evidence-backed draft for human approval.",
        WorkflowTreatment.AUTO_RESOLUTION_CANDIDATE: (
            "Pilot evidence-backed replies behind confidence and human-review gates."
        ),
        WorkflowTreatment.HUMAN_ONLY: (
            "Keep resolution human-controlled and surface relevant context."
        ),
    }
    return f"{opportunity.category_name}: {labels[treatment]}"


def _reasons_for(opportunity: OpportunityScoreResponse, evidence_coverage: float) -> list[str]:
    return [
        f"Train-only opportunity score is {opportunity.score:.2f} using published weights.",
        f"Historical evidence is present for {evidence_coverage:.0%} of train examples.",
        "The proposal includes explicit failure and human-review paths.",
    ]


def _reasons_against(opportunity: OpportunityScoreResponse, evidence_coverage: float) -> list[str]:
    reasons = [
        "The score is heuristic and does not establish production automation quality.",
        "Held-out evaluation is still required before any pilot recommendation.",
    ]
    if opportunity.mandatory_review:
        reasons.insert(0, "Mandatory-review risk prevents autonomous resolution.")
    if evidence_coverage < 0.8:
        reasons.append("Evidence coverage is below the preferred pilot threshold.")
    return reasons


def _minimum_evidence(treatment: WorkflowTreatment) -> float:
    if treatment is WorkflowTreatment.AUTO_RESOLUTION_CANDIDATE:
        return 0.9
    if treatment is WorkflowTreatment.DRAFT_REPLY:
        return 0.75
    return 1.0


def _minimum_confidence(treatment: WorkflowTreatment) -> float:
    if treatment is WorkflowTreatment.AUTO_RESOLUTION_CANDIDATE:
        return 0.95
    if treatment is WorkflowTreatment.DRAFT_REPLY:
        return 0.85
    return 1.0


def _steps(treatment: WorkflowTreatment) -> list[WorkflowStep]:
    common = WorkflowStep(
        step_id="inspect-and-route",
        activity_name="inspect_redacted_ticket",
        input_fields=["ticket_id", "redacted_ticket", "category_id"],
        output_fields=["route", "risk_flags"],
        required_evidence=[EvidenceSourceType.AGGREGATE_PATTERN],
        timeout_seconds=10,
        on_error=WorkflowErrorPath.HUMAN_REVIEW,
        requires_human_approval=False,
    )
    if treatment is WorkflowTreatment.HUMAN_ONLY:
        return [
            common,
            WorkflowStep(
                step_id="human-resolution",
                activity_name="request_human_resolution",
                input_fields=["ticket_id", "risk_flags"],
                output_fields=["review_decision"],
                required_evidence=[EvidenceSourceType.REDACTED_TICKET],
                timeout_seconds=3600,
                on_error=WorkflowErrorPath.FAIL_RUN,
                requires_human_approval=True,
            ),
        ]
    if treatment is WorkflowTreatment.ENRICHMENT:
        return [
            common,
            WorkflowStep(
                step_id="collect-evidence",
                activity_name="request_missing_evidence",
                input_fields=["ticket_id", "missing_evidence"],
                output_fields=["evidence_ids", "review_decision"],
                required_evidence=[EvidenceSourceType.REDACTED_TICKET],
                timeout_seconds=300,
                on_error=WorkflowErrorPath.HUMAN_REVIEW,
                requires_human_approval=True,
            ),
        ]
    if treatment is WorkflowTreatment.ROUTING:
        return [
            common,
            WorkflowStep(
                step_id="route-to-queue",
                activity_name="recommend_support_queue",
                input_fields=["ticket_id", "route"],
                output_fields=["recommended_queue"],
                required_evidence=[EvidenceSourceType.AGGREGATE_PATTERN],
                timeout_seconds=10,
                on_error=WorkflowErrorPath.HUMAN_REVIEW,
                requires_human_approval=True,
            ),
        ]
    return [
        common,
        WorkflowStep(
            step_id="retrieve-evidence",
            activity_name="retrieve_allowed_evidence",
            input_fields=["ticket_id", "category_id"],
            output_fields=["evidence_ids", "evidence_coverage"],
            required_evidence=[
                EvidenceSourceType.REDACTED_TICKET,
                EvidenceSourceType.KNOWLEDGE_ITEM,
            ],
            timeout_seconds=15,
            on_error=WorkflowErrorPath.HUMAN_REVIEW,
            requires_human_approval=False,
        ),
        WorkflowStep(
            step_id="prepare-supported-draft",
            activity_name="prepare_supported_reply",
            input_fields=["ticket_id", "evidence_ids"],
            output_fields=["draft", "citation_ids", "confidence_components"],
            required_evidence=[
                EvidenceSourceType.REDACTED_TICKET,
                EvidenceSourceType.KNOWLEDGE_ITEM,
            ],
            timeout_seconds=30,
            on_error=WorkflowErrorPath.HUMAN_REVIEW,
            requires_human_approval=(treatment is not WorkflowTreatment.AUTO_RESOLUTION_CANDIDATE),
        ),
    ]
