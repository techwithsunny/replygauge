import hashlib
import json
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from resolvelab_api.evaluation import InProcessEvaluationRunner, SampleRunRequest
from resolvelab_api.main import create_app
from resolvelab_api.n8n_export import generate_n8n_workflow, validate_n8n_workflow

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
CONTRACT_PATH = REPOSITORY_ROOT / "fixtures/exports/n8n/v1/contract.json"


def _report():  # type: ignore[no-untyped-def]
    return InProcessEvaluationRunner(REPOSITORY_ROOT).run_sample(SampleRunRequest())


def test_generated_workflow_is_deterministic_inactive_and_fixture_compatible() -> None:
    report = _report()
    first = generate_n8n_workflow(report)
    second = generate_n8n_workflow(report)
    workflow = json.loads(first.workflow_json)
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))

    assert first == second
    assert first.active is False
    assert first.contains_credentials is False
    assert first.target == contract["target"]
    assert first.checksum == (
        f"sha256:{hashlib.sha256(first.workflow_json.encode('utf-8')).hexdigest()}"
    )
    assert workflow["active"] is False
    assert workflow["nodes"][0]["type"] == "n8n-nodes-base.manualTrigger"
    assert [
        {"name": node["name"], "type": node["type"], "typeVersion": node["typeVersion"]}
        for node in workflow["nodes"]
    ] == contract["nodes"]


def test_workflow_contains_identifiers_gates_and_no_live_integration_values() -> None:
    report = _report()
    workflow_json = generate_n8n_workflow(report).workflow_json
    lowered = workflow_json.lower()

    for value in (
        report.run.run_id,
        report.workflow_candidate.workflow_candidate_id,
        report.workflow_candidate.version,
        str(report.workflow_candidate.thresholds.minimum_evidence_coverage),
        str(report.workflow_candidate.thresholds.minimum_confidence_score),
        "idempotency_key",
        "RESOLVELAB_API_BASE_URL",
        "RESOLVELAB_API_TOKEN",
    ):
        assert value in workflow_json
    for forbidden in (
        '"credentials"',
        "http://",
        "https://",
        "webhook",
        "scheduletrigger",
        '"active": true',
    ):
        assert forbidden not in lowered


def test_validator_rejects_active_or_outbound_workflows() -> None:
    workflow = json.loads(generate_n8n_workflow(_report()).workflow_json)

    active = {**workflow, "active": True}
    with pytest.raises(ValueError, match="inactive"):
        validate_n8n_workflow(active)

    outbound = json.loads(json.dumps(workflow))
    outbound["nodes"].append(
        {
            "id": "synthetic-test-node",
            "name": "Forbidden HTTP",
            "parameters": {"url": "https://invalid.example"},
            "position": [0, 0],
            "type": "n8n-nodes-base.httpRequest",
            "typeVersion": 4.2,
        }
    )
    with pytest.raises(ValueError, match="not allowed"):
        validate_n8n_workflow(outbound)


@pytest.mark.anyio
async def test_sample_n8n_export_endpoint_uses_the_sample_results_contract() -> None:
    app = create_app(evaluation_runner=InProcessEvaluationRunner(REPOSITORY_ROOT))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        results = await client.post("/api/v1/sample/runs", json={})
        export = await client.post("/api/v1/sample/exports/n8n", json={})

    assert results.status_code == 200
    assert export.status_code == 200
    assert export.headers["x-resolvelab-sample-cache"] == "hit"
    payload = export.json()
    assert payload["run_id"] == results.json()["run"]["run_id"]
    assert payload["export_type"] == "n8n_template"
    assert payload["requires_review"] is True
    assert json.loads(payload["content"])["active"] is False
