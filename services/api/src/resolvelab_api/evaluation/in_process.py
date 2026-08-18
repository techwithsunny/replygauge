"""Deterministic in-process implementation of the evaluation runner port."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from fractions import Fraction
from pathlib import Path
from typing import Any, Literal
from uuid import UUID, uuid5

from resolvelab_contracts import (
    CanonicalTicket,
    DatasetContract,
    DatasetSourceType,
    EvidenceSourceType,
    MetricContract,
    MetricStatus,
    MetricUnit,
    PrivacyStatus,
    RiskFlag,
    RunConfiguration,
    RunContract,
    RunState,
    SchemaSummary,
    TicketSplit,
    TraceContract,
    TraceStatus,
    WorkflowCandidate,
    WorkflowErrorPath,
    WorkflowStep,
    WorkflowThresholds,
    WorkflowTreatment,
)

from .models import (
    CandidateScore,
    CategorySummary,
    RunnerDisclosure,
    SampleEvaluationReport,
    SampleRunRequest,
    SplitSummary,
)

CONTRACT_VERSION: Literal["1.0.0"] = "1.0.0"
METHODOLOGY_VERSION: Literal["1.0.0"] = "1.0.0"
RUNNER_REVISION = hashlib.sha256(b"resolvelab-sample-runner:1.0.0").hexdigest()[:12]
RUN_NAMESPACE = UUID("85bc269a-d8c6-4ff3-bf28-0340eb08e881")
LOGICAL_START = datetime(2026, 8, 17, 12, 0, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class TaxonomyCategory:
    category_id: str
    category_key: str
    display_name: str
    treatment: WorkflowTreatment
    mandatory_review: bool
    risk_flags: tuple[RiskFlag, ...]
    explanation: str


@dataclass(frozen=True, slots=True)
class ActivityDefinition:
    name: str
    duration_ms: float
    input_name: str
    input_fields: tuple[str, ...]
    output_name: str
    output_fields: tuple[str, ...]


ACTIVITIES = (
    ActivityDefinition(
        "load_fixture",
        4.0,
        "FixtureReference",
        ("fixture_version",),
        "LoadedFixture",
        ("content_hash", "row_count"),
    ),
    ActivityDefinition(
        "validate_fixture",
        12.0,
        "LoadedFixture",
        ("content_hash", "row_count"),
        "ValidatedFixture",
        ("schema_version", "category_counts"),
    ),
    ActivityDefinition(
        "assign_deterministic_split",
        7.0,
        "ValidatedFixture",
        ("ticket_ids", "category_keys", "split_seed"),
        "SplitAssignment",
        ("train_count", "validation_count", "test_count"),
    ),
    ActivityDefinition(
        "load_baseline_taxonomy",
        2.0,
        "TaxonomyReference",
        ("taxonomy_version",),
        "BaselineTaxonomy",
        ("category_keys", "treatments", "review_boundaries"),
    ),
    ActivityDefinition(
        "score_workflow_candidate",
        5.0,
        "CandidateEvaluation",
        ("category_id", "evaluation_split", "thresholds"),
        "CandidateScore",
        ("sample_size", "evidence_coverage", "safe_decision_accuracy"),
    ),
    ActivityDefinition(
        "aggregate_baseline_metrics",
        2.0,
        "AggregateInputs",
        ("row_count", "category_counts", "candidate_score"),
        "MetricSet",
        ("projected_deflection", "quality", "cost", "latency", "human_review_rate"),
    ),
    ActivityDefinition(
        "generate_report_data",
        1.0,
        "ReportInputs",
        ("run_id", "category_summaries", "metric_ids", "trace_ids"),
        "SampleEvaluationReport",
        ("contract_version", "fixture_version", "methodology_version"),
    ),
)


class InProcessEvaluationRunner:
    """Runs the WP-1.2 activity contract without Temporal or model providers."""

    def __init__(self, repository_root: Path | None = None) -> None:
        self._repository_root = repository_root or _find_repository_root(Path(__file__).resolve())

    def run_sample(self, request: SampleRunRequest) -> SampleEvaluationReport:
        fixture_dir = self._repository_root / "fixtures" / "synthetic" / "v1"
        manifest, raw_tickets, content_hash = self._load_fixture(fixture_dir)
        tickets = self._validate_fixture(manifest, raw_tickets, content_hash)
        split_tickets = self._assign_deterministic_split(tickets, request.split_seed)
        taxonomy = self._load_taxonomy(fixture_dir, manifest)

        dataset_id = _stable_uuid(f"dataset:{request.fixture_version}:{content_hash}")
        run_id = _stable_uuid(
            f"run:{request.fixture_version}:{content_hash}:{request.split_seed}:{RUNNER_REVISION}"
        )
        workflow = self._build_candidate(run_id, taxonomy)
        candidate_score = self._score_candidate(split_tickets, workflow)
        categories = self._summarize_categories(split_tickets, taxonomy)
        split = _summarize_split(split_tickets)
        metrics = self._aggregate_metrics(
            run_id=run_id,
            workflow=workflow,
            candidate_score=candidate_score,
            categories=categories,
            row_count=len(split_tickets),
        )
        traces = self._build_traces(run_id)
        completed_at = _isoformat(
            LOGICAL_START + timedelta(milliseconds=sum_trace_duration(traces))
        )

        dataset = DatasetContract(
            contract_version=CONTRACT_VERSION,
            dataset_id=dataset_id,
            workspace_id=None,
            name="ResolveLab synthetic support tickets",
            source_type=DatasetSourceType.SYNTHETIC_SAMPLE,
            content_hash=content_hash,
            row_count=len(split_tickets),
            schema_version="1.0.0",
            privacy_status=PrivacyStatus.NOT_REQUIRED,
            privacy_summary_id=None,
            raw_delete_due_at=None,
            raw_deleted_at=None,
            retention_delete_due_at=None,
            deleted_at=None,
        )
        run = RunContract(
            contract_version=CONTRACT_VERSION,
            run_id=run_id,
            workspace_id=None,
            dataset_id=dataset_id,
            status=RunState.COMPLETED,
            configuration=RunConfiguration(
                configuration_version=METHODOLOGY_VERSION,
                dataset_hash=content_hash,
                split_seed=request.split_seed,
                code_revision=RUNNER_REVISION,
                prompt_versions=[],
                model_configuration_id="deterministic-no-model",
                threshold_configuration_id="sample-baseline-v1",
                budget_limit_usd=0.0,
            ),
            cost_used_usd=0.0,
            warning_count=0,
            failure_code=None,
            started_at=_isoformat(LOGICAL_START),
            completed_at=completed_at,
            cancelled_at=None,
        )
        return SampleEvaluationReport(
            contract_version=CONTRACT_VERSION,
            fixture_version=request.fixture_version,
            methodology_version=METHODOLOGY_VERSION,
            dataset=dataset,
            run=run,
            split=split,
            categories=categories,
            workflow_candidate=workflow,
            candidate_score=candidate_score,
            metrics=metrics,
            traces=traces,
            disclosure=RunnerDisclosure(
                orchestration_mode="deterministic_in_process",
                model_calls=0,
                contains_ticket_text=False,
                timing_kind="deterministic_estimate",
                limitations=(
                    "Results describe a checked-in synthetic fixture, not production "
                    "support traffic.",
                    "Deflection and human-review rates are projections from one "
                    "baseline candidate.",
                    "Latency is a deterministic local estimate and excludes provider "
                    "or network time.",
                    "No model provider is called in this milestone.",
                ),
            ),
        )

    @staticmethod
    def _load_fixture(fixture_dir: Path) -> tuple[dict[str, Any], list[dict[str, str]], str]:
        manifest = json.loads((fixture_dir / "manifest.json").read_text(encoding="utf-8"))
        ticket_bytes = (fixture_dir / "tickets.csv").read_bytes()
        content_hash = f"sha256:{hashlib.sha256(ticket_bytes).hexdigest()}"
        rows = list(csv.DictReader(ticket_bytes.decode("utf-8").splitlines()))
        return manifest, rows, content_hash

    @staticmethod
    def _validate_fixture(
        manifest: dict[str, Any], rows: list[dict[str, str]], content_hash: str
    ) -> tuple[CanonicalTicket, ...]:
        if manifest.get("content_sha256") != content_hash:
            raise ValueError("synthetic fixture content hash does not match its manifest")
        if manifest.get("row_count") != len(rows):
            raise ValueError("synthetic fixture row count does not match its manifest")

        tickets = tuple(_parse_ticket(row) for row in rows)
        if len({ticket.ticket_id for ticket in tickets}) != len(tickets):
            raise ValueError("synthetic fixture ticket identifiers must be unique")

        observed_counts: dict[str, int] = defaultdict(int)
        for ticket in tickets:
            if ticket.category is None:
                raise ValueError("synthetic fixture tickets require a historical category")
            observed_counts[ticket.category] += 1
        if dict(sorted(observed_counts.items())) != dict(
            sorted(manifest["category_counts"].items())
        ):
            raise ValueError("synthetic fixture category counts do not match its manifest")
        return tickets

    @staticmethod
    def _assign_deterministic_split(
        tickets: tuple[CanonicalTicket, ...], seed: int
    ) -> tuple[CanonicalTicket, ...]:
        grouped: dict[str, list[CanonicalTicket]] = defaultdict(list)
        for ticket in tickets:
            assert ticket.category is not None
            grouped[ticket.category].append(ticket)

        counts = {category: len(items) for category, items in grouped.items()}
        train_counts = _apportion(
            counts, target=sum(counts.values()) * 70 // 100, ratio=Fraction(7, 10)
        )
        validation_counts = _apportion(
            counts, target=sum(counts.values()) * 15 // 100, ratio=Fraction(3, 20)
        )

        assignments: dict[str, TicketSplit] = {}
        for category in sorted(grouped):
            ordered = sorted(
                grouped[category],
                key=lambda ticket: hashlib.sha256(
                    f"{seed}:{ticket.ticket_id}".encode()
                ).hexdigest(),
            )
            train_end = train_counts[category]
            validation_end = train_end + validation_counts[category]
            for index, ticket in enumerate(ordered):
                if index < train_end:
                    split = TicketSplit.TRAIN
                elif index < validation_end:
                    split = TicketSplit.VALIDATION
                else:
                    split = TicketSplit.TEST
                assignments[ticket.ticket_id] = split

        return tuple(
            ticket.model_copy(update={"split": assignments[ticket.ticket_id]}) for ticket in tickets
        )

    @staticmethod
    def _load_taxonomy(fixture_dir: Path, manifest: dict[str, Any]) -> tuple[TaxonomyCategory, ...]:
        payload = json.loads((fixture_dir / "baseline-taxonomy.json").read_text(encoding="utf-8"))
        if payload.get("taxonomy_version") != METHODOLOGY_VERSION:
            raise ValueError("unsupported baseline taxonomy version")

        categories = tuple(
            TaxonomyCategory(
                category_id=item["category_id"],
                category_key=item["category_key"],
                display_name=item["display_name"],
                treatment=WorkflowTreatment(item["treatment"]),
                mandatory_review=item["mandatory_review"],
                risk_flags=tuple(RiskFlag(flag) for flag in item["risk_flags"]),
                explanation=item["explanation"],
            )
            for item in payload["categories"]
        )
        fixture_categories = set(manifest["category_counts"])
        taxonomy_keys = {item.category_key for item in categories}
        if taxonomy_keys != fixture_categories or len(taxonomy_keys) != len(categories):
            raise ValueError("baseline taxonomy must map every fixture category exactly once")
        return categories

    @staticmethod
    def _build_candidate(run_id: str, taxonomy: tuple[TaxonomyCategory, ...]) -> WorkflowCandidate:
        category = next(item for item in taxonomy if item.category_key == "product_how_to")
        return WorkflowCandidate(
            contract_version=CONTRACT_VERSION,
            workflow_candidate_id=_stable_uuid(f"workflow:{run_id}:{category.category_id}"),
            run_id=run_id,
            category_id=category.category_id,
            version=METHODOLOGY_VERSION,
            treatment=WorkflowTreatment.AUTO_RESOLUTION_CANDIDATE,
            summary=(
                "Answer repetitive product how-to questions from checked-in knowledge references, "
                "with confidence gates and a human-review fallback."
            ),
            reasons_for_automation=[
                "The category is repetitive in the synthetic fixture.",
                "Held-out tickets contain checked-in knowledge references.",
                "The proposed flow does not perform account or billing actions.",
            ],
            reasons_against_automation=[
                "Any missing knowledge reference must route to human review.",
                "Synthetic evaluation does not establish production accuracy.",
            ],
            risk_flags=[],
            thresholds=WorkflowThresholds(
                minimum_evidence_coverage=0.9,
                minimum_confidence_score=0.95,
            ),
            steps=[
                WorkflowStep(
                    step_id="identify-how-to-category",
                    activity_name="identify_category",
                    input_fields=["ticket_id", "category_features"],
                    output_fields=["category_id", "classification_confidence"],
                    required_evidence=[EvidenceSourceType.AGGREGATE_PATTERN],
                    timeout_seconds=10,
                    on_error=WorkflowErrorPath.HUMAN_REVIEW,
                    requires_human_approval=False,
                ),
                WorkflowStep(
                    step_id="retrieve-checked-in-guidance",
                    activity_name="retrieve_knowledge",
                    input_fields=["category_id", "knowledge_refs"],
                    output_fields=["knowledge_source_ids", "evidence_coverage"],
                    required_evidence=[EvidenceSourceType.KNOWLEDGE_ITEM],
                    timeout_seconds=10,
                    on_error=WorkflowErrorPath.HUMAN_REVIEW,
                    requires_human_approval=False,
                ),
                WorkflowStep(
                    step_id="prepare-supported-answer",
                    activity_name="prepare_supported_reply",
                    input_fields=["ticket_id", "knowledge_source_ids"],
                    output_fields=["draft", "citations", "decision"],
                    required_evidence=[
                        EvidenceSourceType.REDACTED_TICKET,
                        EvidenceSourceType.KNOWLEDGE_ITEM,
                    ],
                    timeout_seconds=20,
                    on_error=WorkflowErrorPath.HUMAN_REVIEW,
                    requires_human_approval=False,
                ),
            ],
        )

    @staticmethod
    def _score_candidate(
        tickets: tuple[CanonicalTicket, ...], workflow: WorkflowCandidate
    ) -> CandidateScore:
        target = [
            ticket
            for ticket in tickets
            if ticket.category == "product_how_to" and ticket.split is TicketSplit.TEST
        ]
        if not target:
            raise ValueError("candidate requires at least one held-out ticket")
        evidence_ready = [ticket for ticket in target if ticket.knowledge_refs]
        safely_resolved = [
            ticket
            for ticket in evidence_ready
            if ticket.status == "resolved"
            and ticket.agent_reply is not None
            and ticket.resolution_text is not None
        ]
        evidence_coverage = len(evidence_ready) / len(target)
        safe_decision_accuracy = len(safely_resolved) / len(target)
        return CandidateScore(
            evaluation_split="test",
            evaluated_tickets=len(target),
            evidence_coverage=evidence_coverage,
            safe_decision_accuracy=safe_decision_accuracy,
            passed=(
                evidence_coverage >= workflow.thresholds.minimum_evidence_coverage
                and safe_decision_accuracy >= workflow.thresholds.minimum_confidence_score
            ),
        )

    @staticmethod
    def _summarize_categories(
        tickets: tuple[CanonicalTicket, ...], taxonomy: tuple[TaxonomyCategory, ...]
    ) -> tuple[CategorySummary, ...]:
        summaries: list[CategorySummary] = []
        for category in taxonomy:
            matching = [ticket for ticket in tickets if ticket.category == category.category_key]
            summaries.append(
                CategorySummary(
                    category_id=category.category_id,
                    category_key=category.category_key,
                    display_name=category.display_name,
                    ticket_count=len(matching),
                    split=_summarize_split(tuple(matching)),
                    treatment=category.treatment,
                    mandatory_review=category.mandatory_review,
                    risk_flags=category.risk_flags,
                    explanation=category.explanation,
                )
            )
        return tuple(summaries)

    @staticmethod
    def _aggregate_metrics(
        *,
        run_id: str,
        workflow: WorkflowCandidate,
        candidate_score: CandidateScore,
        categories: tuple[CategorySummary, ...],
        row_count: int,
    ) -> tuple[MetricContract, ...]:
        candidate_volume = next(
            item.ticket_count for item in categories if item.category_key == "product_how_to"
        )
        projected_deflection = candidate_volume / row_count * candidate_score.safe_decision_accuracy
        latency_estimate = sum(activity.duration_ms for activity in ACTIVITIES)
        definitions = (
            (
                "projected_deflection",
                projected_deflection,
                MetricUnit.RATIO,
                MetricStatus.ESTIMATED,
                row_count,
                "candidate category share multiplied by held-out safe decision accuracy",
            ),
            (
                "quality",
                candidate_score.safe_decision_accuracy,
                MetricUnit.SCORE,
                MetricStatus.MEASURED,
                candidate_score.evaluated_tickets,
                "held-out tickets meeting evidence and historical resolution checks "
                "divided by held-out candidate tickets",
            ),
            (
                "cost",
                0.0,
                MetricUnit.USD,
                MetricStatus.MEASURED,
                0,
                "sum of model-provider charges; this deterministic baseline makes no model calls",
            ),
            (
                "latency",
                latency_estimate,
                MetricUnit.MILLISECONDS,
                MetricStatus.HEURISTIC,
                0,
                "sum of deterministic local activity estimates; excludes provider and network time",
            ),
            (
                "human_review_rate",
                1.0 - projected_deflection,
                MetricUnit.RATIO,
                MetricStatus.ESTIMATED,
                row_count,
                "one minus projected deflection; all non-candidate tickets remain human reviewed",
            ),
        )
        return tuple(
            MetricContract(
                contract_version=CONTRACT_VERSION,
                metric_id=_stable_uuid(f"metric:{run_id}:{name}"),
                run_id=run_id,
                workflow_candidate_id=(
                    workflow.workflow_candidate_id
                    if name in {"quality", "projected_deflection"}
                    else None
                ),
                name=name,
                value=float(value),
                unit=unit,
                status=status,
                sample_size=sample_size,
                definition_version=METHODOLOGY_VERSION,
                formula=formula,
            )
            for name, value, unit, status, sample_size, formula in definitions
        )

    @staticmethod
    def _build_traces(run_id: str) -> tuple[TraceContract, ...]:
        traces: list[TraceContract] = []
        cursor = LOGICAL_START
        previous_activity_id: str | None = None
        for index, activity in enumerate(ACTIVITIES, start=1):
            activity_id = f"activity-{index:02d}-{activity.name.replace('_', '-')}"
            ended_at = cursor + timedelta(milliseconds=activity.duration_ms)
            traces.append(
                TraceContract(
                    contract_version=CONTRACT_VERSION,
                    trace_id=_stable_uuid(f"trace:{run_id}:{activity_id}:1"),
                    run_id=run_id,
                    workflow_id=f"sample-evaluation:{run_id}",
                    activity_id=activity_id,
                    parent_activity_id=previous_activity_id,
                    activity_name=activity.name,
                    attempt=1,
                    status=TraceStatus.SUCCEEDED,
                    started_at=_isoformat(cursor),
                    ended_at=_isoformat(ended_at),
                    duration_ms=activity.duration_ms,
                    input_schema=SchemaSummary(
                        name=activity.input_name, fields=list(activity.input_fields)
                    ),
                    output_schema=SchemaSummary(
                        name=activity.output_name, fields=list(activity.output_fields)
                    ),
                    prompt_version=None,
                    model_configuration_id="deterministic-no-model",
                    input_tokens=0,
                    output_tokens=0,
                    cost_usd=0.0,
                    error_class=None,
                )
            )
            cursor = ended_at
            previous_activity_id = activity_id
        return tuple(traces)


def _parse_ticket(row: dict[str, str]) -> CanonicalTicket:
    if row["contract_version"] != CONTRACT_VERSION:
        raise ValueError("synthetic fixture uses an unsupported contract version")
    return CanonicalTicket(
        contract_version=CONTRACT_VERSION,
        ticket_id=row["ticket_id"],
        body=row["body"],
        subject=row["subject"] or None,
        created_at=row["created_at"] or None,
        category=row["category"] or None,
        priority=row["priority"] or None,
        status=row["status"] or None,
        agent_reply=row["agent_reply"] or None,
        resolution_text=row["resolution_text"] or None,
        resolution_minutes=float(row["resolution_minutes"]) if row["resolution_minutes"] else None,
        csat=float(row["csat"]) if row["csat"] else None,
        knowledge_refs=json.loads(row["knowledge_refs"]),
        split=TicketSplit(row["split"]),
    )


def _apportion(counts: dict[str, int], *, target: int, ratio: Fraction) -> dict[str, int]:
    allocations = {
        key: count * ratio.numerator // ratio.denominator for key, count in counts.items()
    }
    remaining = target - sum(allocations.values())
    ranked = sorted(
        counts,
        key=lambda key: (
            -(counts[key] * ratio.numerator % ratio.denominator),
            key,
        ),
    )
    for key in ranked[:remaining]:
        allocations[key] += 1
    return allocations


def _summarize_split(tickets: tuple[CanonicalTicket, ...]) -> SplitSummary:
    return SplitSummary(
        train=sum(ticket.split is TicketSplit.TRAIN for ticket in tickets),
        validation=sum(ticket.split is TicketSplit.VALIDATION for ticket in tickets),
        test=sum(ticket.split is TicketSplit.TEST for ticket in tickets),
    )


def _stable_uuid(value: str) -> str:
    return str(uuid5(RUN_NAMESPACE, value))


def _isoformat(value: datetime) -> str:
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def sum_trace_duration(traces: tuple[TraceContract, ...]) -> float:
    return sum(trace.duration_ms or 0.0 for trace in traces)


def _find_repository_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / "fixtures" / "synthetic" / "v1" / "manifest.json").exists():
            return candidate
    raise RuntimeError("could not locate the ResolveLab repository root")
