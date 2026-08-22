import hashlib
import json
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from resolvelab_api.evaluation import InProcessEvaluationRunner, SampleRunRequest
from resolvelab_api.implementation_brief import generate_implementation_brief
from resolvelab_api.main import create_app

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
REQUIRED_SECTIONS = (
    "Executive recommendation",
    "Identifier ledger",
    "Dataset and method",
    "Ranked categories",
    "Proposed pilot workflow",
    "Quality, cost, latency, and review metrics",
    "Assumptions and limitations",
    "Reliability controls",
    "Rollout plan",
    "Risk register",
)


def _report():  # type: ignore[no-untyped-def]
    return InProcessEvaluationRunner(REPOSITORY_ROOT).run_sample(SampleRunRequest())


def test_brief_is_deterministic_complete_and_content_free() -> None:
    report = _report()
    first = generate_implementation_brief(report)
    second = generate_implementation_brief(report)
    manifest = json.loads(
        (REPOSITORY_ROOT / "fixtures/synthetic/v1/manifest.json").read_text(encoding="utf-8")
    )

    assert first == second
    assert first.contains_ticket_examples is False
    assert first.checksum == (
        f"sha256:{hashlib.sha256(first.markdown.encode('utf-8')).hexdigest()}"
    )
    assert all(f"## {section}" in first.markdown for section in REQUIRED_SECTIONS)
    assert "No ticket text or ticket examples are included" in first.markdown
    assert "SYN-0001" not in first.markdown
    for canary in manifest["canaries"]:
        assert canary["value"] not in first.markdown


def test_brief_records_reproducibility_identifiers_and_exact_metrics() -> None:
    report = _report()
    export = generate_implementation_brief(report)
    configuration = report.run.configuration

    for identifier in (
        report.run.run_id,
        report.dataset.dataset_id,
        configuration.dataset_hash,
        str(configuration.split_seed),
        configuration.code_revision,
        configuration.model_configuration_id,
        configuration.threshold_configuration_id,
        report.workflow_candidate.workflow_candidate_id,
        report.workflow_candidate.version,
        report.fixture_version,
        report.methodology_version,
    ):
        assert identifier in export.markdown
    assert "None (deterministic baseline; zero model calls)" in export.markdown

    for metric in report.metrics:
        value = "unavailable" if metric.value is None else json.dumps(metric.value)
        expected_row = (
            f"`{metric.name}` | {value} | `{metric.unit.value}` | "
            f"`{metric.status.value}` | {metric.sample_size} | "
            f"`{metric.definition_version}` | {metric.formula} |"
        )
        assert expected_row in export.markdown


def test_report_derived_markdown_is_escaped() -> None:
    report = _report()
    malicious = report.categories[0].model_copy(
        update={"display_name": "[click](https://invalid.example)|`unsafe`\n# heading"}
    )
    modified = report.model_copy(update={"categories": (malicious, *report.categories[1:])})

    markdown = generate_implementation_brief(modified).markdown

    assert "[click](https://invalid.example)" not in markdown
    assert "|`unsafe`" not in markdown
    assert "\n# heading" not in markdown
    assert "&#91;click&#93;(https://invalid.example)&#124;&#96;unsafe&#96; # heading" in markdown


@pytest.mark.anyio
async def test_sample_brief_endpoint_matches_the_results_contract() -> None:
    app = create_app(evaluation_runner=InProcessEvaluationRunner(REPOSITORY_ROOT))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        results = await client.post("/api/v1/sample/runs", json={})
        export = await client.post("/api/v1/sample/exports/brief", json={})

    assert results.status_code == 200
    assert export.status_code == 200
    assert export.headers["x-replygauge-sample-cache"] == "hit"
    payload = export.json()
    assert payload["run_id"] == results.json()["run"]["run_id"]
    assert payload["export_type"] == "markdown_brief"
    assert payload["requires_review"] is True
    assert payload["content_type"] == "text/markdown; charset=utf-8"
    for metric in results.json()["metrics"]:
        assert f"`{metric['name']}`" in payload["content"]
        assert f"| {json.dumps(metric['value'])} | `{metric['unit']}` |" in payload["content"]
