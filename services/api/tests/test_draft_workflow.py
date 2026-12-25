"""LangGraph draft workflow: one wider search, no way round human review, no tracing upload."""

import socket
from collections.abc import Mapping
from typing import Any
from uuid import UUID

import pytest
from langsmith import utils as langsmith_utils
from pydantic import ValidationError
from resolvelab_api.draft_decisions import DraftPolicyContext, GeneratedDraft
from resolvelab_api.draft_workflow import DraftRun, run_draft_workflow
from resolvelab_api.evidence import (
    DraftClaim,
    EvidencePackResponse,
    EvidenceQuery,
    EvidenceSource,
)
from resolvelab_api.model_gateway import DeterministicFakeProvider, ModelOperation
from resolvelab_api.model_gateway.gateway import ProviderRequest
from resolvelab_contracts import (
    ConfidenceComponents,
    EvidenceCitation,
    ModelDecision,
    ModelOutput,
    RiskFlag,
)

WORKSPACE_ID = UUID("10000000-0000-4000-8000-000000000001")
DATASET_ID = UUID("30000000-0000-4000-8000-000000000003")
CATEGORY_ID = UUID("40000000-0000-4000-8000-000000000004")
TICKET_ID = UUID("50000000-0000-4000-8000-000000000005")
RUN_ID = UUID("60000000-0000-4000-8000-000000000006")
ANSWER = "Rotate the signing secret from the webhook settings page."


def sources(count: int) -> tuple[EvidenceSource, ...]:
    """Tickets that repeat the question rank first; the one that answers it ranks last."""
    echoes = tuple(
        EvidenceSource(
            source_type="redacted_ticket",
            source_id_hash=f"{index:064x}",
            redacted_content=f"Deliveries fail with an invalid signature error, report {index}.",
        )
        for index in range(count - 1)
    )
    answer = EvidenceSource(
        source_type="redacted_ticket", source_id_hash="f" * 64, redacted_content=ANSWER
    )
    return (*echoes, answer)


def output(
    *,
    draft: str | None = None,
    evidence_id: str | None = None,
    decision: str = "insufficient_evidence",
    risks: tuple[RiskFlag, ...] = (),
) -> ModelOutput:
    return ModelOutput(
        contract_version="1.0.0",
        draft=draft,
        citations=[]
        if evidence_id is None
        else [
            EvidenceCitation(
                contract_version="1.0.0",
                evidence_id=evidence_id,
                source_type="redacted_ticket",
                source_id="not-trusted",
                redacted_excerpt=None,
                claim_ids=["draft-response"],
            )
        ],
        decision=decision,
        risk_flags=list(risks),
        missing_information=["An answer."] if decision == "insufficient_evidence" else [],
        confidence_components=ConfidenceComponents(
            retrieval_coverage=0.0,
            answer_consistency=0.0,
            validation_score=0.0,
            risk_penalty=0.0,
            overall_score=0.0,
        ),
    )


class AnswerSeekingGenerator:
    """Drafts only when the answering ticket is in the evidence it was given."""

    def __init__(self, fallback: ModelOutput | None = None) -> None:
        self.fallback = fallback or output()
        self.evidence_counts: list[int] = []
        self.tracing_enabled: list[object] = []

    def generate(
        self,
        *,
        workspace_id: UUID,
        context: DraftPolicyContext,
        query: EvidenceQuery,
        evidence_pack: EvidencePackResponse,
        active_evidence: Mapping[str, str],
    ) -> GeneratedDraft:
        del workspace_id, context, query, evidence_pack
        self.evidence_counts.append(len(active_evidence))
        self.tracing_enabled.append(langsmith_utils.tracing_is_enabled())
        found = next((key for key, text in active_evidence.items() if text == ANSWER), None)
        return GeneratedDraft(
            output=self.fallback
            if found is None
            else output(draft=ANSWER, evidence_id=found, decision="draft_ready"),
            model_call_id=UUID(int=len(active_evidence)),
            request_fingerprint=f"{len(active_evidence):064x}",
            model_configuration_id="deterministic-test-v1",
            prompt_version="1.0.0",
        )

    def close(self) -> None:
        pass


class PackStore:
    def __init__(self) -> None:
        self.packs: dict[UUID, EvidencePackResponse] = {}
        self.contents: dict[str, str] = {}
        self.withdrawn: set[str] = set()

    def get_pack(
        self, *, workspace_id: UUID, evidence_pack_id: UUID
    ) -> EvidencePackResponse | None:
        assert workspace_id == WORKSPACE_ID
        return self.packs.get(evidence_pack_id)

    def save_pack(
        self,
        *,
        workspace_id: UUID,
        sources: Mapping[str, EvidenceSource],
        response: EvidencePackResponse,
    ) -> None:
        assert workspace_id == WORKSPACE_ID
        assert response.evidence_pack_id not in self.packs
        self.packs[response.evidence_pack_id] = response
        self.contents |= {key: source.redacted_content for key, source in sources.items()}

    def load_active_evidence(
        self, *, workspace_id: UUID, dataset_id: UUID, evidence_pack_id: UUID
    ) -> dict[str, str]:
        assert (workspace_id, dataset_id) == (WORKSPACE_ID, DATASET_ID)
        items = (item.evidence_id for item in self.packs[evidence_pack_id].items)
        return {key: self.contents[key] for key in items if key not in self.withdrawn}


def draft_run(
    generator: AnswerSeekingGenerator,
    store: PackStore,
    *,
    source_count: int,
    risk: RiskFlag | None = None,
) -> DraftRun:
    return DraftRun(
        workspace_id=WORKSPACE_ID,
        dataset_id=DATASET_ID,
        category_id=CATEGORY_ID,
        policy=DraftPolicyContext(
            run_id=RUN_ID,
            minimum_evidence_coverage=0.8,
            minimum_confidence_score=0.8,
            mandatory_review=risk is not None,
            risk_flags=() if risk is None else (risk,),
        ),
        query=EvidenceQuery(
            ticket_id=TICKET_ID, redacted_text="Deliveries fail with an invalid signature error."
        ),
        sources=sources(source_count),
        evidence_repository=store,  # type: ignore[arg-type]
        generator=generator,
    )


def test_missing_evidence_widens_the_search_once_and_cites_what_it_finds() -> None:
    generator, store = AnswerSeekingGenerator(), PackStore()

    decision = run_draft_workflow(draft_run(generator, store, source_count=12))

    assert generator.evidence_counts == [8, 12]
    assert decision.decision is ModelDecision.DRAFT_READY
    assert decision.model_call_id == UUID(int=12)
    assert decision.earlier_model_call_ids == (UUID(int=8),)
    assert decision.draft == ANSWER
    wider_pack = store.packs[decision.evidence_pack_id]
    answer = next(item for item in wider_pack.items if item.redacted_excerpt == ANSWER)
    assert len(wider_pack.items) == 12
    assert [item.evidence_id for item in decision.citations] == [answer.evidence_id]
    assert len(store.packs) == 2


def test_withdrawn_evidence_is_neither_drafted_from_nor_cited() -> None:
    generator, store = AnswerSeekingGenerator(), PackStore()
    first = run_draft_workflow(draft_run(generator, store, source_count=12))
    store.withdrawn = {item.evidence_id for item in first.citations}

    decision = run_draft_workflow(draft_run(generator, store, source_count=12))

    assert first.decision is ModelDecision.DRAFT_READY
    assert generator.evidence_counts == [8, 12, 8, 11]
    assert decision.decision is ModelDecision.INSUFFICIENT_EVIDENCE


def test_search_stops_after_the_second_attempt() -> None:
    generator, store = AnswerSeekingGenerator(), PackStore()

    decision = run_draft_workflow(draft_run(generator, store, source_count=40))

    assert generator.evidence_counts == [8, 20]
    assert decision.decision is ModelDecision.INSUFFICIENT_EVIDENCE
    assert decision.draft is None


@pytest.mark.parametrize("source_count", [3, 8])
def test_search_does_not_repeat_when_there_is_nothing_more_to_read(source_count: int) -> None:
    generator = AnswerSeekingGenerator()
    run = draft_run(generator, PackStore(), source_count=source_count + 1)
    run = DraftRun(
        **{name: getattr(run, name) for name in DraftRun.__slots__ if name != "sources"},
        sources=run.sources[:-1],
    )

    decision = run_draft_workflow(run)

    assert generator.evidence_counts == [source_count]
    assert decision.decision is ModelDecision.INSUFFICIENT_EVIDENCE


UNSUPPORTED = {"draft": "We refunded you yesterday.", "evidence_id": "ev_" + "0" * 32}


@pytest.mark.parametrize(
    ("fallback", "policy_risk", "expected"),
    [
        (output(), RiskFlag.REFUND, ModelDecision.NEEDS_HUMAN_REVIEW),
        (output(risks=(RiskFlag.SECURITY,)), None, ModelDecision.NEEDS_HUMAN_REVIEW),
        (output(decision="needs_human_review"), None, ModelDecision.NEEDS_HUMAN_REVIEW),
        (
            output(**UNSUPPORTED, decision="draft_ready"),
            None,
            ModelDecision.NEEDS_HUMAN_REVIEW,
        ),
        (output(**UNSUPPORTED), None, ModelDecision.INSUFFICIENT_EVIDENCE),
    ],
    ids=[
        "policy-risk",
        "generator-risk",
        "generator-asks-for-person",
        "unsupported-draft",
        "unsupported-draft-labelled-insufficient",
    ],
)
def test_wider_search_never_gets_past_a_request_for_a_person(
    fallback: ModelOutput, policy_risk: RiskFlag | None, expected: ModelDecision
) -> None:
    generator = AnswerSeekingGenerator(fallback)

    decision = run_draft_workflow(
        draft_run(generator, PackStore(), source_count=12, risk=policy_risk)
    )

    assert generator.evidence_counts == [8]
    assert decision.decision is expected
    assert decision.draft is None


class FailingGenerator(AnswerSeekingGenerator):
    """Fails on the given attempt with an error that quotes ticket text."""

    def __init__(self, fail_on: int) -> None:
        super().__init__()
        self.fail_on = fail_on

    def generate(self, **kwargs: Any) -> GeneratedDraft:
        generated = super().generate(**kwargs)
        if len(self.evidence_counts) == self.fail_on:
            raise RuntimeError("synthetic private marker")
        return generated


def test_failed_wider_search_keeps_the_first_abstention(caplog: pytest.LogCaptureFixture) -> None:
    generator, store = FailingGenerator(fail_on=2), PackStore()

    decision = run_draft_workflow(draft_run(generator, store, source_count=12))

    assert generator.evidence_counts == [8, 12]
    assert decision.decision is ModelDecision.INSUFFICIENT_EVIDENCE
    assert len(store.packs[decision.evidence_pack_id].items) == 8
    assert "RuntimeError" in caplog.text
    assert "synthetic private marker" not in caplog.text


def test_failed_first_attempt_is_not_hidden() -> None:
    with pytest.raises(RuntimeError, match="synthetic private marker"):
        run_draft_workflow(draft_run(FailingGenerator(fail_on=1), PackStore(), source_count=12))


def test_validation_errors_do_not_quote_ticket_text() -> None:
    with pytest.raises(ValidationError) as error:
        DraftClaim(claim_id="draft-response", text="synthetic private marker " * 100)

    assert "synthetic private marker" not in str(error.value)


def test_running_api_does_not_keep_prompts_in_memory() -> None:
    provider = DeterministicFakeProvider(record_requests=False)
    provider.generate(
        ProviderRequest(
            operation=ModelOperation.REPLY_JUDGE,
            prompt="synthetic private marker",
            input_payload={},
            output_schema={},
            timeout_seconds=1,
            max_output_tokens=1,
            request_fingerprint="a" * 64,
            attempt=1,
        )
    )

    assert provider.requests == []


def test_ticket_text_is_not_traced_even_when_langsmith_is_switched_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("the draft workflow opened a network connection")

    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", "synthetic-key")
    langsmith_utils.get_env_var.cache_clear()
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    generator = AnswerSeekingGenerator()
    try:
        assert langsmith_utils.tracing_is_enabled() is True
        run_draft_workflow(draft_run(generator, PackStore(), source_count=12))
    finally:
        monkeypatch.undo()
        langsmith_utils.get_env_var.cache_clear()

    assert generator.tracing_enabled == [False, False]
