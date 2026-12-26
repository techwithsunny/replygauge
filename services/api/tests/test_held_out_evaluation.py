"""Held-out metric formulas, leakage guards, and reproducibility tests."""

import json
from dataclasses import replace
from pathlib import Path
from uuid import UUID

import pytest
from resolvelab_api.draft_decisions import (
    ConfidenceComponentResponse,
    DraftDecisionResponse,
)
from resolvelab_api.held_out_evaluation import (
    DeterministicRuleReplyJudge,
    EvaluationContext,
    HeldOutCase,
    HeldOutEvaluationRequest,
    evaluate_held_out,
)
from resolvelab_contracts import EvidenceCitation, ModelDecision

DATASET_ID = UUID("10000000-0000-4000-8000-000000000001")
GENERATION_ID = UUID("20000000-0000-4000-8000-000000000002")
CATEGORY_A = UUID("30000000-0000-4000-8000-000000000003")
CATEGORY_B = UUID("40000000-0000-4000-8000-000000000004")
REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


def evaluation_context() -> EvaluationContext:
    return EvaluationContext(
        dataset_id=DATASET_ID,
        generation_id=GENERATION_ID,
        dataset_hash="a" * 64,
        split_seed=20_260_817,
        taxonomy_pipeline_version="category-pipeline-v1",
        workflow_generator_version="1.0.0",
    )


def draft_decision(
    index: int,
    *,
    confidence: float,
    decision: ModelDecision = ModelDecision.DRAFT_READY,
    model_configuration_id: str = "generation-v1",
) -> DraftDecisionResponse:
    draft = "Follow the verified setup steps and confirm the synthetic workspace is ready."
    citations = (
        EvidenceCitation(
            contract_version="1.0.0",
            evidence_id=f"evidence-{index}",
            source_type="redacted_ticket",
            source_id=f"source-{index}",
            redacted_excerpt="Follow the verified setup steps.",
            claim_ids=["draft-response"],
        ),
    )
    return DraftDecisionResponse(
        draft_decision_id=UUID(f"50000000-0000-4000-8000-{index:012d}"),
        dataset_id=DATASET_ID,
        category_id=CATEGORY_A if index < 3 else CATEGORY_B,
        ticket_id=UUID(f"60000000-0000-4000-8000-{index:012d}"),
        evidence_pack_id=UUID(f"70000000-0000-4000-8000-{index:012d}"),
        decision=decision,
        draft=draft if decision is ModelDecision.DRAFT_READY else None,
        citations=citations if decision is ModelDecision.DRAFT_READY else (),
        risk_flags=(),
        missing_information=(
            ("A verified procedure is required.",)
            if decision is ModelDecision.INSUFFICIENT_EVIDENCE
            else ()
        ),
        confidence_components=(
            ConfidenceComponentResponse(
                key="retrieval_coverage",
                label="Citation coverage",
                score=1,
                explanation="All claims cite active evidence.",
            ),
            ConfidenceComponentResponse(
                key="answer_consistency",
                label="Evidence consistency",
                score=1,
                explanation="The draft overlaps its evidence.",
            ),
            ConfidenceComponentResponse(
                key="validation_score",
                label="Validation result",
                score=1,
                explanation="All citations validate.",
            ),
            ConfidenceComponentResponse(
                key="risk_penalty",
                label="Risk penalty",
                score=0,
                explanation="No mandatory risk is present.",
            ),
        ),
        confidence_rubric_score=confidence,
        minimum_confidence_score=0.8,
        minimum_evidence_coverage=0.8,
        reasons=("Deterministic test outcome.",),
        model_call_id=UUID(f"80000000-0000-4000-8000-{index:012d}"),
        model_configuration_id=model_configuration_id,
        prompt_version="1.0.0",
    )


def cases() -> tuple[HeldOutCase, ...]:
    return (
        HeldOutCase(
            ticket_id=UUID("60000000-0000-4000-8000-000000000001"),
            category_id=CATEGORY_A,
            split="test",
            evidence_splits=("train",),
            actual_label="setup",
            predicted_label="setup",
            reference_resolution=(
                "Follow the verified setup steps and confirm the synthetic workspace is ready."
            ),
            decision=draft_decision(1, confidence=0.9),
            model_cost_usd=0.01,
            model_latency_ms=100,
        ),
        HeldOutCase(
            ticket_id=UUID("60000000-0000-4000-8000-000000000002"),
            category_id=CATEGORY_A,
            split="test",
            evidence_splits=("train",),
            actual_label="setup",
            predicted_label="billing",
            reference_resolution=(
                "Follow the verified setup steps and confirm the synthetic workspace is ready."
            ),
            decision=draft_decision(2, confidence=0.75),
            model_cost_usd=0.01,
            model_latency_ms=200,
        ),
        HeldOutCase(
            ticket_id=UUID("60000000-0000-4000-8000-000000000003"),
            category_id=CATEGORY_B,
            split="test",
            evidence_splits=("train",),
            actual_label="billing",
            predicted_label="billing",
            reference_resolution="Escalate this synthetic billing example to a person.",
            decision=draft_decision(
                3,
                confidence=0.9,
                decision=ModelDecision.NEEDS_HUMAN_REVIEW,
            ),
            model_cost_usd=0.01,
            model_latency_ms=300,
        ),
        HeldOutCase(
            ticket_id=UUID("60000000-0000-4000-8000-000000000004"),
            category_id=CATEGORY_B,
            split="test",
            evidence_splits=(),
            actual_label="billing",
            predicted_label="billing",
            reference_resolution=None,
            decision=None,
            model_cost_usd=0.01,
            model_latency_ms=400,
        ),
    )


def test_metric_formulas_threshold_sweep_and_baseline_are_exact() -> None:
    report = evaluate_held_out(
        context=evaluation_context(),
        cases=cases(),
        request=HeldOutEvaluationRequest(
            generation_id=GENERATION_ID,
            confidence_threshold=0.8,
            evidence_threshold=0.8,
            threshold_sweep=(0.7, 0.8, 0.95),
        ),
        judge=DeterministicRuleReplyJudge(),
    )

    assert report.routing.accuracy.value == 0.75
    assert report.routing.macro_f1.value == pytest.approx(0.73335)
    assert report.routing.status.value == "directional"
    assert report.reply.human_review_rate.value == 0.5
    assert report.reply.abstention_rate.value == 0.25
    assert report.baseline.projected_deflection.value == 0
    assert report.baseline.human_review_rate.value == 1
    assert report.baseline.quality.value is None
    assert report.baseline.cost_per_evaluated_ticket.value == 0
    assert report.baseline.per_ticket_p95_latency.value == 0
    assert report.candidate.automation_coverage.value == 0.25
    assert report.candidate.quality.value == 1
    assert report.candidate.projected_deflection.value == 0.25
    assert report.candidate.human_review_rate.value == 0.75
    assert report.candidate.cost_per_evaluated_ticket.value == 0.01
    assert report.candidate.cost_per_projected_resolved_ticket.value == 0.04
    assert report.candidate.per_ticket_p50_latency.value == 250
    assert report.candidate.per_ticket_p95_latency.value == 400
    assert report.threshold_sweep[0].automation_coverage == 0.5
    assert report.threshold_sweep[1].automation_coverage == 0.25
    assert report.threshold_sweep[2].automation_coverage == 0
    assert report.threshold_sweep[2].quality is None
    assert "not actual deflection" in report.methodology_note

    public_snapshot = json.loads(
        (REPOSITORY_ROOT / "fixtures/evidence/v1/held-out-regression.json").read_text(
            encoding="utf-8"
        )
    )
    assert public_snapshot["source_test"] == "services/api/tests/test_held_out_evaluation.py"
    assert public_snapshot["sample_size"] == len(cases())
    assert public_snapshot["routing"] == {
        "accuracy": report.routing.accuracy.value,
        "macro_f1": pytest.approx(report.routing.macro_f1.value),
    }
    assert public_snapshot["reply"] == {
        "human_review_rate": report.reply.human_review_rate.value,
        "abstention_rate": report.reply.abstention_rate.value,
    }
    assert public_snapshot["baseline"] == {
        "projected_deflection": report.baseline.projected_deflection.value,
        "human_review_rate": report.baseline.human_review_rate.value,
        "quality": report.baseline.quality.value,
        "cost_per_evaluated_ticket_usd": report.baseline.cost_per_evaluated_ticket.value,
        "cost_per_projected_resolved_ticket_usd": (
            report.baseline.cost_per_projected_resolved_ticket.value
        ),
        "per_ticket_p95_latency_ms": report.baseline.per_ticket_p95_latency.value,
    }
    assert public_snapshot["candidate"] == {
        "projected_deflection": report.candidate.projected_deflection.value,
        "human_review_rate": report.candidate.human_review_rate.value,
        "quality": report.candidate.quality.value,
        "cost_per_evaluated_ticket_usd": report.candidate.cost_per_evaluated_ticket.value,
        "cost_per_projected_resolved_ticket_usd": (
            report.candidate.cost_per_projected_resolved_ticket.value
        ),
        "per_ticket_p95_latency_ms": report.candidate.per_ticket_p95_latency.value,
    }
    assert public_snapshot["threshold_sweep"] == [
        {
            "confidence_threshold": point.threshold,
            "automation_coverage": point.automation_coverage,
        }
        for point in report.threshold_sweep
    ]


@pytest.mark.parametrize(
    ("case_split", "evidence_splits", "message"),
    [
        ("validation", ("train",), "test tickets only"),
        ("test", ("validation",), "train evidence only"),
        ("test", ("test",), "train evidence only"),
    ],
)
def test_evaluator_rejects_taxonomy_or_evidence_leakage(
    case_split: str, evidence_splits: tuple[str, ...], message: str
) -> None:
    original = cases()[0]
    leaking = HeldOutCase(
        ticket_id=original.ticket_id,
        category_id=original.category_id,
        split=case_split,  # type: ignore[arg-type]
        evidence_splits=evidence_splits,  # type: ignore[arg-type]
        actual_label=original.actual_label,
        predicted_label=original.predicted_label,
        reference_resolution=original.reference_resolution,
        decision=original.decision,
    )
    with pytest.raises(ValueError, match=message):
        evaluate_held_out(
            context=evaluation_context(),
            cases=(leaking,),
            request=HeldOutEvaluationRequest(generation_id=GENERATION_ID),
            judge=DeterministicRuleReplyJudge(),
        )


def test_unlabelled_or_unreferenced_inputs_are_honestly_unavailable() -> None:
    original = cases()[3]
    unlabelled = HeldOutCase(
        ticket_id=original.ticket_id,
        category_id=original.category_id,
        split="test",
        evidence_splits=(),
        actual_label=None,
        predicted_label=original.predicted_label,
        reference_resolution=None,
        decision=None,
    )
    report = evaluate_held_out(
        context=evaluation_context(),
        cases=(unlabelled,),
        request=HeldOutEvaluationRequest(generation_id=GENERATION_ID),
        judge=DeterministicRuleReplyJudge(),
    )

    assert report.routing.status.value == "unavailable"
    assert report.routing.accuracy.value is None
    assert report.reply.status.value == "unavailable"
    assert report.reply.task_completion_score.value is None
    assert report.candidate.cost_per_projected_resolved_ticket.value is None


def test_configuration_and_result_identity_are_reproducible() -> None:
    request = HeldOutEvaluationRequest(
        generation_id=GENERATION_ID,
        confidence_threshold=0.8,
        threshold_sweep=(0.8, 0.9),
    )
    first = evaluate_held_out(
        context=evaluation_context(),
        cases=cases(),
        request=request,
        judge=DeterministicRuleReplyJudge(),
    )
    repeated = evaluate_held_out(
        context=evaluation_context(),
        cases=cases(),
        request=request,
        judge=DeterministicRuleReplyJudge(),
    )
    changed = evaluate_held_out(
        context=evaluation_context(),
        cases=cases(),
        request=request.model_copy(update={"confidence_threshold": 0.9}),
        judge=DeterministicRuleReplyJudge(),
    )

    # A paid attempt that failed since the last report has to produce a new one.
    cost_more = evaluate_held_out(
        context=evaluation_context(),
        cases=tuple(replace(item, model_cost_usd=item.model_cost_usd + 0.01) for item in cases()),
        request=request,
        judge=DeterministicRuleReplyJudge(),
    )

    assert repeated == first
    assert len({first.evaluation_id, changed.evaluation_id, cost_more.evaluation_id}) == 3
    assert first.configuration.dataset_hash == "a" * 64
    assert first.configuration.split_seed == 20_260_817


class SameConfigurationJudge(DeterministicRuleReplyJudge):
    configuration_id = "generation-v1"


def test_same_generation_and_judge_configuration_has_explicit_warning() -> None:
    report = evaluate_held_out(
        context=evaluation_context(),
        cases=cases(),
        request=HeldOutEvaluationRequest(generation_id=GENERATION_ID),
        judge=SameConfigurationJudge(),
    )

    assert report.reply.warning is not None
    assert "same model configuration" in report.reply.warning
    assert report.reply.warning in report.limitations
