"""Application-owned orchestration port for evaluation runs."""

from typing import Protocol

from .models import SampleEvaluationReport, SampleRunRequest


class EvaluationRunner(Protocol):
    """Keeps business logic independent of the eventual Temporal adapter."""

    def run_sample(self, request: SampleRunRequest) -> SampleEvaluationReport:
        """Run the checked-in fixture with reproducible inputs."""
        ...
