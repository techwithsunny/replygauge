"""Contract-name dispatch for golden conformance fixtures."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final, Literal

from pydantic import BaseModel

from .models import (
    CanonicalTicket,
    DatasetContract,
    ErrorResponse,
    EvidenceCitation,
    ExportContract,
    LaunchEventContract,
    MetricContract,
    ModelOutput,
    PrivacySummary,
    RunContract,
    TraceContract,
    WorkflowCandidate,
)

type ContractName = Literal[
    "canonical_ticket",
    "dataset",
    "privacy_summary",
    "run",
    "workflow_candidate",
    "evidence_citation",
    "model_output",
    "metric",
    "trace",
    "export",
    "error_response",
    "launch_event",
]

CONTRACT_MODELS: Final[Mapping[ContractName, type[BaseModel]]] = MappingProxyType(
    {
        "canonical_ticket": CanonicalTicket,
        "dataset": DatasetContract,
        "privacy_summary": PrivacySummary,
        "run": RunContract,
        "workflow_candidate": WorkflowCandidate,
        "evidence_citation": EvidenceCitation,
        "model_output": ModelOutput,
        "metric": MetricContract,
        "trace": TraceContract,
        "export": ExportContract,
        "error_response": ErrorResponse,
        "launch_event": LaunchEventContract,
    }
)


def validate_contract(name: ContractName, payload: object) -> BaseModel:
    """Validate one named wire payload and return its immutable model."""

    return CONTRACT_MODELS[name].model_validate(payload)
