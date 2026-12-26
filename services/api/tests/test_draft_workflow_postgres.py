"""PostgreSQL coverage for repeated evaluation and blank evidence."""

from dataclasses import replace
from uuid import uuid4

import psycopg
import pytest
from draft_dataset import DATABASE_URL, delete_seeded, seed_draft_dataset
from psycopg.types.json import Jsonb
from resolvelab_api.draft_decisions import (
    DraftPolicyContext,
    GatewayDraftGenerator,
    PostgresDraftDecisionRepository,
)
from resolvelab_api.draft_workflow import DraftRun, run_draft_workflow
from resolvelab_api.evidence import PostgresEvidenceRepository
from resolvelab_api.held_out_evaluation import (
    DeterministicRuleReplyJudge,
    EvaluationContext,
    HeldOutCase,
    HeldOutEvaluationRequest,
    PostgresHeldOutEvaluationRepository,
    evaluate_held_out,
)
from resolvelab_api.model_gateway import DeterministicFakeProvider, ModelGateway
from resolvelab_api.model_gateway.repository import PostgresGatewayRepository
from resolvelab_worker.privacy import DeterministicPrivacyService
from test_held_out_evaluation import draft_decision


@pytest.mark.integration
def test_new_decisions_can_be_evaluated_and_blank_resolutions_are_not_evidence() -> None:
    seeded = seed_draft_dataset((("   ", "Follow the verified setup steps."), (" \n ", " ")))
    workspace_id, dataset_id, category_id = (
        seeded.workspace_id,
        seeded.dataset_id,
        seeded.category_id,
    )
    generation_id, query_id = seeded.generation_id, seeded.query_id
    evidence_repository = PostgresEvidenceRepository(DATABASE_URL)
    decision_repository = PostgresDraftDecisionRepository(DATABASE_URL)
    gateway_repository = PostgresGatewayRepository(DATABASE_URL)
    generator = GatewayDraftGenerator(
        ModelGateway(
            repository=gateway_repository,
            privacy_service=DeterministicPrivacyService({}),
            provider=DeterministicFakeProvider(),
        ),
        gateway_repository,
    )
    evaluation_repository = PostgresHeldOutEvaluationRepository(DATABASE_URL)
    try:
        query, sources = evidence_repository.load_retrieval_inputs(
            workspace_id=workspace_id,
            dataset_id=dataset_id,
            category_id=category_id,
            ticket_id=query_id,
        )
        assert [item.redacted_content for item in sources] == ["Follow the verified setup steps."]

        assert query is not None
        decisions = []
        for threshold in (0.8, 0.7):
            run = DraftRun(
                workspace_id=workspace_id,
                dataset_id=dataset_id,
                category_id=category_id,
                policy=DraftPolicyContext(
                    run_id=generation_id,
                    minimum_evidence_coverage=threshold,
                    minimum_confidence_score=threshold,
                    mandatory_review=False,
                    risk_flags=(),
                ),
                query=query,
                sources=sources,
                evidence_repository=evidence_repository,
                generator=generator,
            )
            decisions.append(run_draft_workflow(run))
        assert decisions[0].draft_decision_id != decisions[1].draft_decision_id
        for item in (*decisions, decisions[0]):
            decision_repository.save_decision(workspace_id=workspace_id, response=item)
        loaded = evaluation_repository.load_inputs(
            workspace_id=workspace_id, dataset_id=dataset_id, generation_id=generation_id
        )
        assert loaded is not None
        assert [item.decision for item in loaded[1]] == [decisions[0]]

        # A second attempt on the same ticket adds its cost and time to the first.
        earlier_call_id = uuid4()
        with psycopg.connect(DATABASE_URL) as connection:
            connection.execute(
                "SELECT set_config('resolvelab.workspace_id', %s, false)", (str(workspace_id),)
            )
            connection.execute(
                """
                INSERT INTO application.model_calls
                SELECT (jsonb_populate_record(mc, %s)).* FROM application.model_calls mc
                WHERE mc.id = %s
                """,
                (
                    Jsonb(
                        {
                            "id": str(earlier_call_id),
                            "request_fingerprint": "e" * 64,
                            "cost_usd": 0.25,
                            "latency_ms": 1_000,
                        }
                    ),
                    decisions[0].model_call_id,
                ),
            )
            connection.execute(
                """
                UPDATE application.draft_decisions
                SET result_json = result_json || %s WHERE id = %s
                """,
                (
                    Jsonb({"earlier_model_call_ids": [str(earlier_call_id)]}),
                    decisions[0].draft_decision_id,
                ),
            )
        retried = evaluation_repository.load_inputs(
            workspace_id=workspace_id, dataset_id=dataset_id, generation_id=generation_id
        )
        assert retried is not None
        assert retried[1][0].model_cost_usd == loaded[1][0].model_cost_usd + 0.25
        assert retried[1][0].model_latency_ms == loaded[1][0].model_latency_ms + 1_000

        case = HeldOutCase(
            ticket_id=query_id,
            category_id=category_id,
            split="test",
            evidence_splits=("train",),
            actual_label="setup",
            predicted_label="setup",
            reference_resolution="Follow the verified setup steps.",
            decision=draft_decision(1, confidence=0.9),
            model_cost_usd=0,
            model_latency_ms=5,
        )
        context = EvaluationContext(
            dataset_id=dataset_id,
            generation_id=generation_id,
            dataset_hash="a" * 64,
            split_seed=1,
            taxonomy_pipeline_version="v1",
            workflow_generator_version="v1",
        )
        evaluations = [
            evaluate_held_out(
                context=context,
                cases=(item,),
                request=HeldOutEvaluationRequest(generation_id=generation_id),
                judge=DeterministicRuleReplyJudge(),
            )
            for item in (case, replace(case, decision=draft_decision(2, confidence=0.9)))
        ]
        assert evaluations[0].configuration == evaluations[1].configuration
        for evaluation in evaluations:
            evaluation_repository.save_evaluation(workspace_id=workspace_id, response=evaluation)
            assert (
                evaluation_repository.get_evaluation(
                    workspace_id=workspace_id, evaluation_id=evaluation.evaluation_id
                )
                == evaluation
            )
    finally:
        generator.close()
        decision_repository.close()
        evidence_repository.close()
        evaluation_repository.close()
        delete_seeded(seeded.user_id)
