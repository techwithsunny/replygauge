"""LangGraph workflow that retrieves evidence, drafts, checks, and widens the search once."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langsmith import tracing_context
from resolvelab_contracts import ModelDecision

from .draft_decisions import (
    DraftDecisionResponse,
    DraftGenerator,
    DraftPolicyContext,
    GeneratedDraft,
    decide_draft,
)
from .evidence import (
    EvidencePackResponse,
    EvidenceQuery,
    EvidenceRepository,
    EvidenceSource,
    retrieve_evidence,
)

logger = logging.getLogger(__name__)

# Evidence items per attempt. The second attempt runs only when the first finds too little.
RETRIEVAL_LIMITS = (8, 20)


@dataclass(frozen=True, slots=True)
class DraftRun:
    """Inputs and dependencies for one ticket. LangGraph never copies these into its state."""

    workspace_id: UUID
    dataset_id: UUID
    category_id: UUID
    policy: DraftPolicyContext
    query: EvidenceQuery
    sources: tuple[EvidenceSource, ...]
    evidence_repository: EvidenceRepository
    generator: DraftGenerator


class DraftState(TypedDict, total=False):
    attempts: int
    can_widen: bool
    evidence_pack: EvidencePackResponse
    active_evidence: Mapping[str, str]
    generated: GeneratedDraft
    decision: DraftDecisionResponse


def _retrieve(state: DraftState, runtime: Runtime[DraftRun]) -> DraftState:
    run = runtime.context
    attempts = state.get("attempts", 0)
    limit = RETRIEVAL_LIMITS[attempts]
    pack, selected = retrieve_evidence(
        dataset_id=run.dataset_id,
        category_id=run.category_id,
        query=run.query,
        sources=run.sources,
        limit=limit,
    )
    if (
        run.evidence_repository.get_pack(
            workspace_id=run.workspace_id, evidence_pack_id=pack.evidence_pack_id
        )
        is None
    ):
        run.evidence_repository.save_pack(
            workspace_id=run.workspace_id, sources=selected, response=pack
        )
    return {
        "attempts": attempts + 1,
        "can_widen": attempts + 1 < len(RETRIEVAL_LIMITS) and len(run.sources) > limit,
        "evidence_pack": pack,
        # Read back from storage so a withdrawn item can't be drafted from or cited.
        "active_evidence": run.evidence_repository.load_active_evidence(
            workspace_id=run.workspace_id,
            dataset_id=run.dataset_id,
            evidence_pack_id=pack.evidence_pack_id,
        )
        or {},
    }


def _draft(state: DraftState, runtime: Runtime[DraftRun]) -> DraftState:
    run = runtime.context
    return {
        "generated": run.generator.generate(
            workspace_id=run.workspace_id,
            context=run.policy,
            query=run.query,
            evidence_pack=state["evidence_pack"],
            active_evidence=state["active_evidence"],
        )
    }


def _check(state: DraftState, runtime: Runtime[DraftRun]) -> DraftState:
    run = runtime.context
    decision = decide_draft(
        dataset_id=run.dataset_id,
        category_id=run.category_id,
        query=run.query,
        evidence_pack=state["evidence_pack"],
        context=run.policy,
        generated=state["generated"],
        active_evidence=state["active_evidence"],
    )
    previous = state.get("decision")
    if previous is not None:
        # Evaluation adds up the cost and time of every attempt on the ticket.
        decision = decision.model_copy(
            update={
                "earlier_model_call_ids": (
                    *previous.earlier_model_call_ids,
                    previous.model_call_id,
                )
            }
        )
    return {"decision": decision}


def _after_check(state: DraftState) -> Literal["widen", "finish"]:
    """Search again only for missing evidence, never to get past a request for a person."""
    output = state["generated"].output
    missing_evidence = (
        state["decision"].decision is ModelDecision.INSUFFICIENT_EVIDENCE
        and output.decision is ModelDecision.INSUFFICIENT_EVIDENCE
        and output.draft is None
    )
    return "widen" if missing_evidence and state["can_widen"] else "finish"


_builder = StateGraph(DraftState, context_schema=DraftRun)
_builder.add_node("retrieve", _retrieve)
_builder.add_node("draft", _draft)
_builder.add_node("check", _check)
_builder.add_edge(START, "retrieve")
_builder.add_edge("retrieve", "draft")
_builder.add_edge("draft", "check")
_builder.add_conditional_edges("check", _after_check, {"widen": "retrieve", "finish": END})
# No checkpointer, even one inherited from a parent graph: it would store ticket text.
DRAFT_GRAPH = _builder.compile(checkpointer=False)


def run_draft_workflow(run: DraftRun) -> DraftDecisionResponse:
    decision: DraftDecisionResponse | None = None
    # LangSmith would upload ticket text if its environment variables were ever set.
    with tracing_context(enabled=False):
        try:
            for state in DRAFT_GRAPH.stream({}, context=run, stream_mode="values"):
                decision = state.get("decision", decision)
        except Exception as error:
            if decision is None:
                raise
            # The wider search is optional. Keep the first abstention, and log no ticket text.
            logger.warning("Wider evidence search failed: %s", type(error).__name__)
    if decision is None:
        raise RuntimeError("Draft workflow ended without a decision")
    return decision
