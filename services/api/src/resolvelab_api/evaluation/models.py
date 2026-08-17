"""Public API models for the deterministic sample evaluation."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from resolvelab_contracts import (
    ContractVersion,
    DatasetContract,
    MetricContract,
    RiskFlag,
    RunContract,
    TraceContract,
    WorkflowCandidate,
    WorkflowTreatment,
)


class StrictApiModel(BaseModel):
    """Prevent accidental response-shape drift."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class SampleRunRequest(StrictApiModel):
    """Inputs that completely determine a local sample run."""

    fixture_version: Literal["1.0.0"] = "1.0.0"
    split_seed: Annotated[int, Field(ge=0, le=2_147_483_647)] = 20_260_817


class SplitSummary(StrictApiModel):
    train: Annotated[int, Field(ge=0)]
    validation: Annotated[int, Field(ge=0)]
    test: Annotated[int, Field(ge=0)]


class CategorySummary(StrictApiModel):
    category_id: str
    category_key: str
    display_name: str
    ticket_count: Annotated[int, Field(ge=1)]
    split: SplitSummary
    treatment: WorkflowTreatment
    mandatory_review: bool
    risk_flags: tuple[RiskFlag, ...]
    explanation: str


class CandidateScore(StrictApiModel):
    evaluation_split: Literal["test"]
    evaluated_tickets: Annotated[int, Field(ge=1)]
    evidence_coverage: Annotated[float, Field(ge=0, le=1)]
    safe_decision_accuracy: Annotated[float, Field(ge=0, le=1)]
    passed: bool


class RunnerDisclosure(StrictApiModel):
    orchestration_mode: Literal["deterministic_in_process"]
    model_calls: Literal[0]
    contains_ticket_text: Literal[False]
    timing_kind: Literal["deterministic_estimate"]
    limitations: tuple[str, ...]


class SampleEvaluationReport(StrictApiModel):
    """Aggregate-only result safe for the product sample experience."""

    contract_version: ContractVersion
    fixture_version: Literal["1.0.0"]
    methodology_version: Literal["1.0.0"]
    dataset: DatasetContract
    run: RunContract
    split: SplitSummary
    categories: tuple[CategorySummary, ...]
    workflow_candidate: WorkflowCandidate
    candidate_score: CandidateScore
    metrics: tuple[MetricContract, ...]
    traces: tuple[TraceContract, ...]
    disclosure: RunnerDisclosure
