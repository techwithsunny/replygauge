"""Reproducible held-out evaluation metrics and persistence."""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import mean, median
from threading import Lock
from typing import Annotated, Any, Literal, Protocol, cast
from uuid import NAMESPACE_URL, UUID, uuid5

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, ConfigDict, Field, model_validator
from resolvelab_contracts import MetricStatus, ModelDecision, RiskFlag

from .draft_decisions import DECISION_POLICY_VERSION, DraftDecisionResponse
from .model_gateway import GatewayRequest, ModelGateway, ModelOperation, ReplyJudgeInput
from .model_gateway.models import ReplyJudgeOutput
from .model_gateway.repository import GatewayRepository

EVALUATOR_VERSION = "held-out-evaluator-v1"
METRIC_DEFINITION_VERSION = "1.0.0"
MINIMUM_MEASURED_SAMPLE = 30
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
MetricUnit = Literal["ratio", "usd", "milliseconds"]


class StrictEvaluationModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class HeldOutEvaluationRequest(StrictEvaluationModel):
    generation_id: UUID
    confidence_threshold: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)] = 0.85
    evidence_threshold: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)] = 0.8
    threshold_sweep: tuple[Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)], ...] = (
        0.5,
        0.6,
        0.7,
        0.8,
        0.85,
        0.9,
        0.95,
    )

    @model_validator(mode="after")
    def thresholds_are_unique_and_ordered(self) -> HeldOutEvaluationRequest:
        if not self.threshold_sweep or len(set(self.threshold_sweep)) != len(self.threshold_sweep):
            raise ValueError("threshold_sweep must contain unique values")
        if tuple(sorted(self.threshold_sweep)) != self.threshold_sweep:
            raise ValueError("threshold_sweep must be ordered")
        return self


class MetricValue(StrictEvaluationModel):
    name: str
    label: str
    value: float | None
    unit: MetricUnit
    status: MetricStatus
    sample_size: Annotated[int, Field(ge=0)]
    definition_version: Literal["1.0.0"] = "1.0.0"
    formula: str


class PerClassRouting(StrictEvaluationModel):
    label: str
    precision: float
    recall: float
    f1: float
    support: int


class ConfusionCell(StrictEvaluationModel):
    actual: str
    predicted: str
    count: int


class RoutingEvaluation(StrictEvaluationModel):
    status: MetricStatus
    labelled_tickets: int
    accuracy: MetricValue
    macro_f1: MetricValue
    per_class: tuple[PerClassRouting, ...]
    confusion: tuple[ConfusionCell, ...]


class ReplyEvaluation(StrictEvaluationModel):
    status: MetricStatus
    referenced_drafts: int
    evidence_coverage: MetricValue
    unsupported_claim_rate: MetricValue
    task_completion_score: MetricValue
    semantic_similarity: MetricValue
    judge_score: MetricValue
    abstention_rate: MetricValue
    human_review_rate: MetricValue
    judge_configuration_id: str
    warning: str | None


class PerformanceSnapshot(StrictEvaluationModel):
    label: Literal["baseline", "candidate"]
    threshold: float | None
    selected_tickets: int
    projected_auto_resolved_tickets: int
    automation_coverage: MetricValue
    quality: MetricValue
    projected_deflection: MetricValue
    human_review_rate: MetricValue
    cost_per_evaluated_ticket: MetricValue
    cost_per_projected_resolved_ticket: MetricValue
    per_ticket_p50_latency: MetricValue
    per_ticket_p95_latency: MetricValue


class ThresholdSweepPoint(StrictEvaluationModel):
    threshold: float
    selected_tickets: int
    projected_auto_resolved_tickets: int
    automation_coverage: float
    quality: float | None
    projected_deflection: float
    human_review_rate: float
    status: MetricStatus


class EvaluationExample(StrictEvaluationModel):
    ticket_id: UUID
    category_id: UUID
    actual_label: str | None
    predicted_label: str
    decision: ModelDecision
    confidence_rubric_score: float
    selected_at_threshold: bool
    passed_reply_rules: bool | None
    reasons: tuple[str, ...]


class EvaluationConfiguration(StrictEvaluationModel):
    evaluator_version: Literal["held-out-evaluator-v1"] = "held-out-evaluator-v1"
    dataset_hash: str
    split_seed: int
    taxonomy_pipeline_version: str
    workflow_generator_version: str
    decision_policy_version: str
    judge_configuration_id: str
    confidence_threshold: float
    evidence_threshold: float
    threshold_sweep: tuple[float, ...]


class HeldOutEvaluationResponse(StrictEvaluationModel):
    contract_version: Literal["1.0.0"] = "1.0.0"
    evaluation_id: UUID
    dataset_id: UUID
    generation_id: UUID
    evaluator_version: Literal["held-out-evaluator-v1"] = "held-out-evaluator-v1"
    evaluated_tickets: int
    configuration: EvaluationConfiguration
    routing: RoutingEvaluation
    reply: ReplyEvaluation
    baseline: PerformanceSnapshot
    candidate: PerformanceSnapshot
    threshold_sweep: tuple[ThresholdSweepPoint, ...]
    examples: tuple[EvaluationExample, ...]
    limitations: tuple[str, ...]
    methodology_note: str = (
        "Every case is from the test split. Projected deflection is the share of all held-out "
        "tickets that pass evidence, risk, threshold, and reply-quality gates; it is not actual "
        "deflection. Small samples remain directional."
    )


@dataclass(frozen=True, slots=True)
class EvaluationContext:
    dataset_id: UUID
    generation_id: UUID
    dataset_hash: str
    split_seed: int
    taxonomy_pipeline_version: str
    workflow_generator_version: str


@dataclass(frozen=True, slots=True)
class HeldOutCase:
    ticket_id: UUID
    category_id: UUID
    split: Literal["train", "validation", "test"]
    evidence_splits: tuple[Literal["train", "validation", "test"], ...]
    actual_label: str | None
    predicted_label: str
    reference_resolution: str | None
    decision: DraftDecisionResponse | None
    model_cost_usd: float = 0.0
    model_latency_ms: int = 0


@dataclass(frozen=True, slots=True)
class ReplyJudgeResult:
    task_completion_score: float
    supported_claims: int
    unsupported_claims: int
    semantic_similarity: float
    cost_usd: float
    latency_ms: int
    rationale: str


class ReplyJudge(Protocol):
    configuration_id: str

    def judge(
        self, *, draft: str, reference: str, citation_ids: tuple[str, ...]
    ) -> ReplyJudgeResult: ...

    def close(self) -> None: ...


class DeterministicRuleReplyJudge:
    """Independent, account-free judge used by local and CI evaluation."""

    configuration_id = "deterministic-rule-judge-v1"

    def judge(
        self, *, draft: str, reference: str, citation_ids: tuple[str, ...]
    ) -> ReplyJudgeResult:
        similarity = _token_similarity(draft, reference)
        supported = int(bool(citation_ids) and similarity >= 0.25)
        unsupported = int(not supported)
        return ReplyJudgeResult(
            task_completion_score=round(similarity, 4),
            supported_claims=supported,
            unsupported_claims=unsupported,
            semantic_similarity=round(similarity, 4),
            cost_usd=0.0,
            latency_ms=0,
            rationale="Deterministic token overlap is a diagnostic rule, not semantic proof.",
        )

    def close(self) -> None:
        pass


class GatewayReplyJudge:
    """Optional judge adapter kept separate from the reply-generation adapter."""

    def __init__(
        self,
        *,
        gateway: ModelGateway,
        repository: GatewayRepository,
        workspace_id: UUID,
        run_id: UUID,
        configuration_id: str,
        budget_limit_usd: float,
    ) -> None:
        self._gateway = gateway
        self._repository = repository
        self._workspace_id = workspace_id
        self._run_id = run_id
        self._budget_limit_usd = budget_limit_usd
        self.configuration_id = configuration_id

    def judge(
        self, *, draft: str, reference: str, citation_ids: tuple[str, ...]
    ) -> ReplyJudgeResult:
        identity = hashlib.sha256(f"{draft}\0{reference}".encode()).hexdigest()[:20]
        result = self._gateway.execute(
            GatewayRequest(
                workspace_id=self._workspace_id,
                run_id=self._run_id,
                activity_id=f"reply-judge-{identity}",
                operation=ModelOperation.REPLY_JUDGE,
                input=ReplyJudgeInput(
                    draft=draft,
                    reference_resolution=reference,
                    citation_ids=list(citation_ids),
                ),
                budget_limit_usd=self._budget_limit_usd,
            )
        )
        if not isinstance(result.output, ReplyJudgeOutput):
            raise RuntimeError("Reply-judge operation returned an unexpected output type")
        return ReplyJudgeResult(
            task_completion_score=result.output.task_completion_score,
            supported_claims=result.output.supported_claims,
            unsupported_claims=result.output.unsupported_claims,
            semantic_similarity=_token_similarity(draft, reference),
            cost_usd=result.usage.cost_usd,
            latency_ms=result.usage.latency_ms,
            rationale=result.output.rationale,
        )

    def close(self) -> None:
        self._gateway.close()
        self._repository.close()


class HeldOutEvaluationRepository(Protocol):
    def load_inputs(
        self, *, workspace_id: UUID, dataset_id: UUID, generation_id: UUID
    ) -> tuple[EvaluationContext, tuple[HeldOutCase, ...]] | None: ...

    def get_evaluation(
        self, *, workspace_id: UUID, evaluation_id: UUID
    ) -> HeldOutEvaluationResponse | None: ...

    def save_evaluation(
        self, *, workspace_id: UUID, response: HeldOutEvaluationResponse
    ) -> None: ...

    def close(self) -> None: ...


class PostgresHeldOutEvaluationRepository:
    def __init__(self, database_url: str) -> None:
        self._pool = cast(
            ConnectionPool[Connection[dict[str, Any]]],
            ConnectionPool(
                conninfo=database_url,
                kwargs={"autocommit": False, "row_factory": dict_row},
                min_size=0,
                max_size=5,
                name="resolvelab-api-held-out-evaluation",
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

    def load_inputs(
        self, *, workspace_id: UUID, dataset_id: UUID, generation_id: UUID
    ) -> tuple[EvaluationContext, tuple[HeldOutCase, ...]] | None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            context_row = connection.execute(
                """
                SELECT wr.id, wr.generator_version, ca.dataset_hash, ca.split_seed,
                       ca.pipeline_version
                FROM application.workflow_candidate_runs wr
                JOIN application.opportunity_scoring_runs osr ON osr.id = wr.scoring_id
                JOIN application.category_analyses ca ON ca.id = osr.analysis_id
                JOIN application.datasets d ON d.id = wr.dataset_id
                WHERE wr.workspace_id = %s AND wr.dataset_id = %s AND wr.id = %s
                  AND d.deleted_at IS NULL
                """,
                (workspace_id, dataset_id, generation_id),
            ).fetchone()
            if context_row is None:
                return None
            rows = connection.execute(
                """
                SELECT t.id, t.discovered_category_id, t.historical_category,
                       coalesce(c.historical_labels_json->0->>'label', c.name) AS predicted_label,
                       coalesce(t.resolution_text, t.agent_reply) AS reference_resolution,
                       dd.result_json AS decision_json, mc.latency_ms,
                       coalesce(mc.cost_usd, 0) + coalesce(failed.cost_usd, 0) AS cost_usd
                FROM application.tickets t
                JOIN application.categories c ON c.id = t.discovered_category_id
                LEFT JOIN LATERAL (
                  -- Only decisions made with the workflow being evaluated.
                  SELECT made.result_json, made.model_call_id
                  FROM application.draft_decisions made
                  JOIN application.model_calls call ON call.id = made.model_call_id
                  WHERE made.workspace_id = t.workspace_id AND made.dataset_id = t.dataset_id
                    AND made.category_id = t.discovered_category_id AND made.ticket_id = t.id
                    AND call.run_id = %s
                  ORDER BY made.created_at DESC, made.id DESC
                  LIMIT 1
                ) dd ON true
                LEFT JOIN LATERAL (
                  SELECT sum(cost_usd) AS cost_usd, sum(latency_ms) AS latency_ms
                  FROM application.model_calls
                  WHERE workspace_id = t.workspace_id AND (
                    id = dd.model_call_id
                    OR dd.result_json->'earlier_model_call_ids' ? id::text
                  )
                ) mc ON true
                LEFT JOIN LATERAL (
                  -- Every other paid call for this ticket: failed, rejected, or replaced.
                  SELECT sum(paid.actual_cost_usd) AS cost_usd
                  FROM application.budget_reservations paid
                  WHERE paid.workspace_id = t.workspace_id AND paid.ticket_id = t.id
                    AND paid.run_id = %s AND paid.status = 'settled'
                    AND NOT EXISTS (
                      SELECT 1 FROM application.model_calls stored
                      WHERE stored.workspace_id = paid.workspace_id
                        AND stored.request_fingerprint = paid.request_fingerprint
                        AND (
                          stored.id = dd.model_call_id
                          OR dd.result_json->'earlier_model_call_ids' ? stored.id::text
                        )
                    )
                ) failed ON true
                WHERE t.workspace_id = %s AND t.dataset_id = %s AND t.split = 'test'
                ORDER BY t.id
                """,
                (generation_id, generation_id, workspace_id, dataset_id),
            ).fetchall()
        context = EvaluationContext(
            dataset_id=dataset_id,
            generation_id=generation_id,
            dataset_hash=str(context_row["dataset_hash"]),
            split_seed=int(context_row["split_seed"]),
            taxonomy_pipeline_version=str(context_row["pipeline_version"]),
            workflow_generator_version=str(context_row["generator_version"]),
        )
        cases = tuple(
            HeldOutCase(
                ticket_id=UUID(str(row["id"])),
                category_id=UUID(str(row["discovered_category_id"])),
                split="test",
                evidence_splits=() if row["decision_json"] is None else ("train",),
                actual_label=(
                    None if row["historical_category"] is None else str(row["historical_category"])
                ),
                predicted_label=str(row["predicted_label"]),
                reference_resolution=(
                    None
                    if row["reference_resolution"] is None
                    else str(row["reference_resolution"])
                ),
                decision=(
                    None
                    if row["decision_json"] is None
                    else DraftDecisionResponse.model_validate(row["decision_json"])
                ),
                model_cost_usd=float(row["cost_usd"]),
                model_latency_ms=0 if row["latency_ms"] is None else int(row["latency_ms"]),
            )
            for row in rows
        )
        return context, cases

    def get_evaluation(
        self, *, workspace_id: UUID, evaluation_id: UUID
    ) -> HeldOutEvaluationResponse | None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            row = connection.execute(
                """
                SELECT result_json FROM application.held_out_evaluations
                WHERE workspace_id = %s AND id = %s
                """,
                (workspace_id, evaluation_id),
            ).fetchone()
        return None if row is None else HeldOutEvaluationResponse.model_validate(row["result_json"])

    def save_evaluation(self, *, workspace_id: UUID, response: HeldOutEvaluationResponse) -> None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            connection.execute(
                """
                INSERT INTO application.held_out_evaluations (
                  id, workspace_id, dataset_id, generation_id, evaluator_version,
                  configuration_json, result_json
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO NOTHING
                """,
                (
                    response.evaluation_id,
                    workspace_id,
                    response.dataset_id,
                    response.generation_id,
                    response.evaluator_version,
                    Jsonb(response.configuration.model_dump(mode="json")),
                    Jsonb(response.model_dump(mode="json")),
                ),
            )
            metrics = _persisted_metrics(response)
            with connection.cursor() as cursor:
                cursor.executemany(
                    """
                    INSERT INTO application.evaluation_results (
                      id, workspace_id, evaluation_id, metric_name, value, unit, status,
                      sample_size, definition_version, details_json
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (evaluation_id, metric_name) DO NOTHING
                    """,
                    (
                        (
                            uuid5(
                                NAMESPACE_URL,
                                f"resolvelab:evaluation-metric:{response.evaluation_id}:{metric.name}",
                            ),
                            workspace_id,
                            response.evaluation_id,
                            metric.name,
                            metric.value,
                            metric.unit,
                            metric.status.value,
                            metric.sample_size,
                            metric.definition_version,
                            Jsonb({"formula": metric.formula, "label": metric.label}),
                        )
                        for metric in metrics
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


@dataclass(frozen=True, slots=True)
class _JudgedCase:
    case: HeldOutCase
    decision: DraftDecisionResponse | None
    evidence_coverage: float
    validation_score: float
    judge: ReplyJudgeResult | None
    passed: bool | None


def evaluate_held_out(
    *,
    context: EvaluationContext,
    cases: Sequence[HeldOutCase],
    request: HeldOutEvaluationRequest,
    judge: ReplyJudge,
) -> HeldOutEvaluationResponse:
    if not cases:
        raise ValueError("Held-out evaluation requires at least one test ticket")
    if any(case.split != "test" for case in cases):
        raise ValueError("Held-out evaluation accepts test tickets only")
    if any(split != "train" for case in cases for split in case.evidence_splits):
        raise ValueError("Held-out drafts may cite train evidence only")
    if len({case.ticket_id for case in cases}) != len(cases):
        raise ValueError("Held-out ticket identifiers must be unique")

    judged = tuple(_judge_case(case, judge) for case in cases)
    configuration = EvaluationConfiguration(
        dataset_hash=context.dataset_hash,
        split_seed=context.split_seed,
        taxonomy_pipeline_version=context.taxonomy_pipeline_version,
        workflow_generator_version=context.workflow_generator_version,
        # Stored decisions keep the policy they were made under, so name every one that is scored.
        decision_policy_version=", ".join(
            sorted({case.decision.decision_policy_version for case in cases if case.decision})
        )
        or DECISION_POLICY_VERSION,
        judge_configuration_id=judge.configuration_id,
        confidence_threshold=request.confidence_threshold,
        evidence_threshold=request.evidence_threshold,
        threshold_sweep=request.threshold_sweep,
    )
    identity = json.dumps(
        {
            "cases": [
                {
                    "cost_usd": item.case.model_cost_usd,
                    "decision_id": (
                        None if item.decision is None else str(item.decision.draft_decision_id)
                    ),
                    "judge": (
                        None
                        if item.judge is None
                        else {
                            "completion": item.judge.task_completion_score,
                            "supported": item.judge.supported_claims,
                            "unsupported": item.judge.unsupported_claims,
                        }
                    ),
                    "ticket_id": str(item.case.ticket_id),
                }
                for item in judged
            ],
            "configuration": configuration.model_dump(mode="json"),
            "generation_id": str(context.generation_id),
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    evaluation_id = uuid5(NAMESPACE_URL, f"resolvelab:held-out-evaluation:{identity}")
    routing = _routing_evaluation(cases)
    reply = _reply_evaluation(judged, judge.configuration_id)
    baseline = _snapshot(judged, threshold=None, evidence_threshold=request.evidence_threshold)
    candidate = _snapshot(
        judged,
        threshold=request.confidence_threshold,
        evidence_threshold=request.evidence_threshold,
    )
    sweeps = tuple(
        _sweep_point(judged, threshold, request.evidence_threshold)
        for threshold in request.threshold_sweep
    )
    warning = _same_configuration_warning(judged, judge.configuration_id)
    limitations = _limitations(cases, routing.status, reply.status, warning)
    return HeldOutEvaluationResponse(
        evaluation_id=evaluation_id,
        dataset_id=context.dataset_id,
        generation_id=context.generation_id,
        evaluated_tickets=len(cases),
        configuration=configuration,
        routing=routing,
        reply=reply.model_copy(update={"warning": warning}),
        baseline=baseline,
        candidate=candidate,
        threshold_sweep=sweeps,
        examples=tuple(_example(item, request) for item in judged),
        limitations=limitations,
    )


def _judge_case(case: HeldOutCase, judge: ReplyJudge) -> _JudgedCase:
    decision = case.decision
    evidence = _component(decision, "retrieval_coverage")
    validation = _component(decision, "validation_score")
    judged = None
    passed = None
    if decision is not None and decision.draft is not None and case.reference_resolution:
        judged = judge.judge(
            draft=decision.draft,
            reference=case.reference_resolution,
            citation_ids=tuple(citation.evidence_id for citation in decision.citations),
        )
        passed = (
            validation == 1
            and judged.unsupported_claims == 0
            and judged.task_completion_score >= 0.5
        )
    return _JudgedCase(
        case=case,
        decision=decision,
        evidence_coverage=evidence,
        validation_score=validation,
        judge=judged,
        passed=passed,
    )


def _routing_evaluation(cases: Sequence[HeldOutCase]) -> RoutingEvaluation:
    labelled = tuple(case for case in cases if case.actual_label)
    status = _sample_status(len(labelled)) if labelled else MetricStatus.UNAVAILABLE
    if not labelled:
        unavailable = _metric(
            name="routing_accuracy",
            label="Routing accuracy",
            value=None,
            unit="ratio",
            status=status,
            sample_size=0,
            formula="correct historical-category routes / labelled held-out tickets",
        )
        return RoutingEvaluation(
            status=status,
            labelled_tickets=0,
            accuracy=unavailable,
            macro_f1=unavailable.model_copy(
                update={"name": "routing_macro_f1", "label": "Routing macro F1"}
            ),
            per_class=(),
            confusion=(),
        )
    labels = sorted(
        {cast(str, case.actual_label) for case in labelled}
        | {case.predicted_label for case in labelled}
    )
    confusion = {
        (actual, predicted): sum(
            case.actual_label == actual and case.predicted_label == predicted for case in labelled
        )
        for actual in labels
        for predicted in labels
    }
    per_class: list[PerClassRouting] = []
    for label in labels:
        true_positive = confusion[(label, label)]
        predicted_count = sum(confusion[(actual, label)] for actual in labels)
        actual_count = sum(confusion[(label, predicted)] for predicted in labels)
        precision = true_positive / predicted_count if predicted_count else 0.0
        recall = true_positive / actual_count if actual_count else 0.0
        f1 = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)
        per_class.append(
            PerClassRouting(
                label=label,
                precision=round(precision, 4),
                recall=round(recall, 4),
                f1=round(f1, 4),
                support=actual_count,
            )
        )
    accuracy = sum(case.actual_label == case.predicted_label for case in labelled) / len(labelled)
    macro_f1 = mean(item.f1 for item in per_class)
    return RoutingEvaluation(
        status=status,
        labelled_tickets=len(labelled),
        accuracy=_metric(
            name="routing_accuracy",
            label="Routing accuracy",
            value=accuracy,
            unit="ratio",
            status=status,
            sample_size=len(labelled),
            formula="correct historical-category routes / labelled held-out tickets",
        ),
        macro_f1=_metric(
            name="routing_macro_f1",
            label="Routing macro F1",
            value=macro_f1,
            unit="ratio",
            status=status,
            sample_size=len(labelled),
            formula="unweighted mean of per-class F1",
        ),
        per_class=tuple(per_class),
        confusion=tuple(
            ConfusionCell(actual=actual, predicted=predicted, count=confusion[(actual, predicted)])
            for actual in labels
            for predicted in labels
        ),
    )


def _reply_evaluation(
    judged: Sequence[_JudgedCase], judge_configuration_id: str
) -> ReplyEvaluation:
    referenced = tuple(item for item in judged if item.judge is not None)
    status = _sample_status(len(referenced)) if referenced else MetricStatus.UNAVAILABLE
    total = len(judged)
    abstentions = sum(
        item.decision is None or item.decision.decision is ModelDecision.INSUFFICIENT_EVIDENCE
        for item in judged
    )
    reviews = sum(
        item.decision is None or item.decision.decision is not ModelDecision.DRAFT_READY
        for item in judged
    )

    def available(name: str, label: str, values: Sequence[float], formula: str) -> MetricValue:
        return _metric(
            name=name,
            label=label,
            value=mean(values) if values else None,
            unit="ratio",
            status=status,
            sample_size=len(values),
            formula=formula,
        )

    return ReplyEvaluation(
        status=status,
        referenced_drafts=len(referenced),
        evidence_coverage=available(
            "evidence_coverage",
            "Evidence coverage",
            [item.evidence_coverage for item in referenced],
            "supported factual claims / all factual claims",
        ),
        unsupported_claim_rate=available(
            "unsupported_claim_rate",
            "Unsupported-claim rate",
            [
                item.judge.unsupported_claims
                / max(1, item.judge.supported_claims + item.judge.unsupported_claims)
                for item in referenced
                if item.judge is not None
            ],
            "unsupported judged claims / all judged claims",
        ),
        task_completion_score=available(
            "task_completion_score",
            "Task-completion score",
            [item.judge.task_completion_score for item in referenced if item.judge is not None],
            "mean versioned reply-judge rubric score",
        ),
        semantic_similarity=available(
            "semantic_similarity",
            "Resolution similarity",
            [item.judge.semantic_similarity for item in referenced if item.judge is not None],
            "mean token-overlap diagnostic against held-out historical resolution",
        ),
        judge_score=available(
            "judge_score",
            "Independent judge score",
            [item.judge.task_completion_score for item in referenced if item.judge is not None],
            "mean score from the separately configured reply judge",
        ),
        abstention_rate=_metric(
            name="abstention_rate",
            label="Abstention rate",
            value=abstentions / total,
            unit="ratio",
            status=_sample_status(total),
            sample_size=total,
            formula="insufficient-evidence outcomes / evaluated tickets",
        ),
        human_review_rate=_metric(
            name="human_review_rate",
            label="Human-review rate",
            value=reviews / total,
            unit="ratio",
            status=_sample_status(total),
            sample_size=total,
            formula="(needs human review + insufficient evidence) / evaluated tickets",
        ),
        judge_configuration_id=judge_configuration_id,
        warning=None,
    )


def _snapshot(
    judged: Sequence[_JudgedCase], *, threshold: float | None, evidence_threshold: float
) -> PerformanceSnapshot:
    total = len(judged)
    selected = (
        ()
        if threshold is None
        else tuple(item for item in judged if _selected(item, threshold, evidence_threshold))
    )
    passed = sum(item.passed is True for item in selected)
    status = _sample_status(total)
    label: Literal["baseline", "candidate"] = "baseline" if threshold is None else "candidate"
    costs = (
        [0.0] * total
        if label == "baseline"
        else [
            item.case.model_cost_usd + (0 if item.judge is None else item.judge.cost_usd)
            for item in judged
        ]
    )
    latencies = (
        [0] * total
        if label == "baseline"
        else [
            item.case.model_latency_ms + (0 if item.judge is None else item.judge.latency_ms)
            for item in judged
        ]
    )
    return PerformanceSnapshot(
        label=label,
        threshold=threshold,
        selected_tickets=len(selected),
        projected_auto_resolved_tickets=passed,
        automation_coverage=_metric(
            name=f"{label}_automation_coverage",
            label="Automation coverage",
            value=len(selected) / total,
            unit="ratio",
            status=status,
            sample_size=total,
            formula="tickets selected above threshold / evaluated tickets",
        ),
        quality=_metric(
            name=f"{label}_quality",
            label="Quality among selected tickets",
            value=None if not selected else passed / len(selected),
            unit="ratio",
            status=MetricStatus.UNAVAILABLE if not selected else _sample_status(len(selected)),
            sample_size=len(selected),
            formula="selected tickets passing reply rules / selected tickets",
        ),
        projected_deflection=_metric(
            name=f"{label}_projected_deflection",
            label="Projected deflection",
            value=passed / total,
            unit="ratio",
            status=status,
            sample_size=total,
            formula="eligible correct-enough held-out tickets / all held-out tickets",
        ),
        human_review_rate=_metric(
            name=f"{label}_human_review_rate",
            label="Human-review rate",
            value=(total - len(selected)) / total,
            unit="ratio",
            status=status,
            sample_size=total,
            formula="tickets not selected for automation / evaluated tickets",
        ),
        cost_per_evaluated_ticket=_metric(
            name=f"{label}_cost_per_evaluated_ticket",
            label="Cost per evaluated ticket",
            value=sum(costs) / total,
            unit="usd",
            status=MetricStatus.ESTIMATED,
            sample_size=total,
            formula="total model and judge cost / evaluated tickets",
        ),
        cost_per_projected_resolved_ticket=_metric(
            name=f"{label}_cost_per_projected_resolved_ticket",
            label="Cost per projected resolved ticket",
            value=None if passed == 0 else sum(costs) / passed,
            unit="usd",
            status=MetricStatus.UNAVAILABLE if passed == 0 else MetricStatus.ESTIMATED,
            sample_size=passed,
            formula="total model and judge cost / projected auto-resolved tickets",
        ),
        per_ticket_p50_latency=_metric(
            name=f"{label}_per_ticket_p50_latency",
            label="Per-ticket p50 latency",
            value=median(latencies),
            unit="milliseconds",
            status=MetricStatus.ESTIMATED,
            sample_size=total,
            formula="median recorded model and judge latency per evaluated ticket",
        ),
        per_ticket_p95_latency=_metric(
            name=f"{label}_per_ticket_p95_latency",
            label="Per-ticket p95 latency",
            value=_nearest_rank_percentile(latencies, 0.95),
            unit="milliseconds",
            status=MetricStatus.ESTIMATED,
            sample_size=total,
            formula="nearest-rank p95 recorded model and judge latency per evaluated ticket",
        ),
    )


def _sweep_point(
    judged: Sequence[_JudgedCase], threshold: float, evidence_threshold: float
) -> ThresholdSweepPoint:
    selected = tuple(item for item in judged if _selected(item, threshold, evidence_threshold))
    passed = sum(item.passed is True for item in selected)
    total = len(judged)
    return ThresholdSweepPoint(
        threshold=threshold,
        selected_tickets=len(selected),
        projected_auto_resolved_tickets=passed,
        automation_coverage=round(len(selected) / total, 4),
        quality=None if not selected else round(passed / len(selected), 4),
        projected_deflection=round(passed / total, 4),
        human_review_rate=round((total - len(selected)) / total, 4),
        status=_sample_status(total),
    )


def _selected(item: _JudgedCase, threshold: float, evidence_threshold: float) -> bool:
    return bool(
        item.decision is not None
        and item.decision.decision is ModelDecision.DRAFT_READY
        and item.decision.confidence_rubric_score >= threshold
        and item.evidence_coverage >= evidence_threshold
        and not set(item.decision.risk_flags) - {RiskFlag.INSUFFICIENT_EVIDENCE}
    )


def _example(item: _JudgedCase, request: HeldOutEvaluationRequest) -> EvaluationExample:
    decision = item.decision
    return EvaluationExample(
        ticket_id=item.case.ticket_id,
        category_id=item.case.category_id,
        actual_label=item.case.actual_label,
        predicted_label=item.case.predicted_label,
        decision=(ModelDecision.INSUFFICIENT_EVIDENCE if decision is None else decision.decision),
        confidence_rubric_score=0 if decision is None else decision.confidence_rubric_score,
        selected_at_threshold=_selected(
            item, request.confidence_threshold, request.evidence_threshold
        ),
        passed_reply_rules=item.passed,
        reasons=(
            ("No persisted held-out draft decision was available.",)
            if decision is None
            else decision.reasons
        ),
    )


def _metric(
    *,
    name: str,
    label: str,
    value: float | None,
    unit: MetricUnit,
    status: MetricStatus,
    sample_size: int,
    formula: str,
) -> MetricValue:
    resolved = None if value is None else round(float(value), 6)
    return MetricValue(
        name=name,
        label=label,
        value=resolved,
        unit=unit,
        status=status,
        sample_size=sample_size,
        formula=formula,
    )


def _component(decision: DraftDecisionResponse | None, key: str) -> float:
    if decision is None:
        return 0.0
    return next((item.score for item in decision.confidence_components if item.key == key), 0.0)


def _sample_status(sample_size: int) -> MetricStatus:
    return (
        MetricStatus.MEASURED
        if sample_size >= MINIMUM_MEASURED_SAMPLE
        else MetricStatus.DIRECTIONAL
    )


def _token_similarity(left: str, right: str) -> float:
    left_tokens = set(TOKEN_PATTERN.findall(left.casefold()))
    right_tokens = set(TOKEN_PATTERN.findall(right.casefold()))
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / len(left_tokens | right_tokens)


def _nearest_rank_percentile(values: Sequence[int], percentile: float) -> float:
    ordered = sorted(values)
    rank = max(1, math.ceil(percentile * len(ordered)))
    return float(ordered[rank - 1])


def _same_configuration_warning(
    judged: Sequence[_JudgedCase], judge_configuration_id: str
) -> str | None:
    generation_configs = {
        item.decision.model_configuration_id for item in judged if item.decision is not None
    }
    if judge_configuration_id in generation_configs:
        return (
            "The reply judge uses the same model configuration as generation; treat judge scores "
            "as directional and review them independently."
        )
    return None


def _limitations(
    cases: Sequence[HeldOutCase],
    routing_status: MetricStatus,
    reply_status: MetricStatus,
    warning: str | None,
) -> tuple[str, ...]:
    items = [
        "Projected deflection estimates eligibility on historical held-out tickets; it is not "
        "observed production deflection.",
        "Historical resolutions are diagnostics and may not represent a complete or ideal answer.",
    ]
    if routing_status is not MetricStatus.MEASURED:
        items.append(
            "Routing quality is directional or unavailable because the labelled sample is small."
        )
    if reply_status is not MetricStatus.MEASURED:
        items.append(
            "Reply-quality metrics are directional or unavailable because too few referenced "
            "drafts exist."
        )
    if any(case.decision is None for case in cases):
        items.append(
            "Tickets without a persisted draft decision are counted as abstentions, not "
            "successful drafts."
        )
    if warning:
        items.append(warning)
    return tuple(items)


def _persisted_metrics(response: HeldOutEvaluationResponse) -> tuple[MetricValue, ...]:
    return (
        response.routing.accuracy,
        response.routing.macro_f1,
        response.reply.evidence_coverage,
        response.reply.unsupported_claim_rate,
        response.reply.task_completion_score,
        response.reply.semantic_similarity,
        response.reply.judge_score,
        response.reply.abstention_rate,
        response.reply.human_review_rate,
        response.candidate.automation_coverage,
        response.candidate.quality,
        response.candidate.projected_deflection,
        response.candidate.cost_per_evaluated_ticket,
        response.candidate.cost_per_projected_resolved_ticket,
        response.candidate.per_ticket_p50_latency,
        response.candidate.per_ticket_p95_latency,
    )
