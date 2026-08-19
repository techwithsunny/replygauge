from datetime import UTC, datetime
from pathlib import Path

import pytest
from resolvelab_api.evaluation import InProcessEvaluationRunner, SampleRunRequest
from resolvelab_api.export_delivery import deliver_sample_export
from resolvelab_api.implementation_brief import generate_implementation_brief
from resolvelab_api.n8n_export import generate_n8n_workflow

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


def _report():  # type: ignore[no-untyped-def]
    return InProcessEvaluationRunner(REPOSITORY_ROOT).run_sample(SampleRunRequest())


@pytest.mark.parametrize("kind", ["brief", "n8n"])
def test_sample_export_delivery_is_review_gated_and_expires_after_fifteen_minutes(
    kind: str,
) -> None:
    report = _report()
    generated = (
        generate_implementation_brief(report) if kind == "brief" else generate_n8n_workflow(report)
    )

    artifact = deliver_sample_export(
        generated,
        generated_at=datetime(2026, 8, 18, 12, 30, tzinfo=UTC),
    )

    assert artifact.run_id == report.run.run_id
    assert artifact.status == "ready"
    assert artifact.requires_review is True
    assert artifact.created_at == "2026-08-18T12:30:00.000Z"
    assert artifact.expires_at == "2026-08-18T12:45:00.000Z"
    assert artifact.content
    assert artifact.checksum == generated.checksum
    assert len(artifact.warnings) >= 3
    assert len(artifact.setup_instructions) >= 3


def test_sample_export_delivery_rejects_naive_timestamps() -> None:
    with pytest.raises(ValueError, match="timezone aware"):
        deliver_sample_export(
            generate_implementation_brief(_report()),
            generated_at=datetime(2026, 8, 18, 12, 30),
        )
