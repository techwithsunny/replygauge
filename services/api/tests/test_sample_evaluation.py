import json
from dataclasses import replace
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from resolvelab_api.config import Settings
from resolvelab_api.evaluation import InProcessEvaluationRunner, SampleRunRequest
from resolvelab_api.main import create_app

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


def _run(seed: int = 20_260_817):
    return InProcessEvaluationRunner(REPOSITORY_ROOT).run_sample(SampleRunRequest(split_seed=seed))


def test_same_fixture_version_and_seed_produce_identical_reports() -> None:
    first = _run().model_dump(mode="json")
    second = _run().model_dump(mode="json")

    assert first == second
    assert first["run"]["configuration"]["split_seed"] == 20_260_817
    assert first["run"]["configuration"]["model_configuration_id"] == ("deterministic-no-model")


def test_split_is_stratified_complete_and_seeded() -> None:
    report = _run()

    assert report.split.model_dump() == {"train": 210, "validation": 45, "test": 45}
    assert sum(category.ticket_count for category in report.categories) == 300
    assert all(
        category.split.train + category.split.validation + category.split.test
        == category.ticket_count
        for category in report.categories
    )
    assert _run(seed=7).run.run_id != report.run.run_id


def test_runner_scores_one_safe_candidate_without_model_calls() -> None:
    report = _run()
    metrics = {metric.name: metric for metric in report.metrics}

    assert report.workflow_candidate.treatment == "auto_resolution_candidate"
    assert report.candidate_score.evaluation_split == "test"
    assert report.candidate_score.passed is True
    assert report.disclosure.model_calls == 0
    assert report.run.cost_used_usd == 0
    assert metrics["cost"].value == 0
    assert metrics["cost"].status == "measured"
    assert metrics["latency"].status == "heuristic"
    assert metrics["projected_deflection"].status == "estimated"
    assert metrics["human_review_rate"].status == "estimated"


def test_trace_list_records_each_activity_without_payloads() -> None:
    report = _run()
    manifest = json.loads(
        (REPOSITORY_ROOT / "fixtures/synthetic/v1/manifest.json").read_text(encoding="utf-8")
    )
    serialized = report.model_dump_json()

    assert [trace.activity_name for trace in report.traces] == [
        "load_fixture",
        "validate_fixture",
        "assign_deterministic_split",
        "load_baseline_taxonomy",
        "score_workflow_candidate",
        "aggregate_baseline_metrics",
        "generate_report_data",
    ]
    assert all(trace.attempt == 1 for trace in report.traces)
    assert all(trace.duration_ms is not None for trace in report.traces)
    assert all(trace.status == "succeeded" for trace in report.traces)
    assert report.disclosure.contains_ticket_text is False
    assert "[Synthetic sample]" not in serialized
    assert "SYN-0001" not in serialized
    for canary in manifest["canaries"]:
        assert canary["value"] not in serialized


@pytest.mark.anyio
async def test_sample_run_endpoint_returns_the_aggregate_report() -> None:
    async with AsyncClient(
        transport=ASGITransport(
            app=create_app(evaluation_runner=InProcessEvaluationRunner(REPOSITORY_ROOT))
        ),
        base_url="http://test",
    ) as client:
        response = await client.post("/api/v1/sample/runs", json={})
        repeated = await client.post("/api/v1/sample/runs", json={})

    assert response.status_code == 200
    assert response.headers["x-resolvelab-sample-cache"] == "miss"
    assert repeated.headers["x-resolvelab-sample-cache"] == "hit"
    assert repeated.json() == response.json()
    payload = response.json()
    assert payload["fixture_version"] == "1.0.0"
    assert payload["dataset"]["row_count"] == 300
    assert payload["split"] == {"train": 210, "validation": 45, "test": 45}
    assert len(payload["traces"]) == 7


@pytest.mark.anyio
async def test_sample_run_endpoint_rejects_unsupported_or_invalid_inputs() -> None:
    async with AsyncClient(
        transport=ASGITransport(
            app=create_app(evaluation_runner=InProcessEvaluationRunner(REPOSITORY_ROOT))
        ),
        base_url="http://test",
    ) as client:
        unsupported = await client.post("/api/v1/sample/runs", json={"fixture_version": "2.0.0"})
        invalid_seed = await client.post("/api/v1/sample/runs", json={"split_seed": -1})

    assert unsupported.status_code == 422
    assert invalid_seed.status_code == 422


@pytest.mark.anyio
async def test_sample_endpoint_enforces_daily_budget_and_kill_switch() -> None:
    runner = InProcessEvaluationRunner(REPOSITORY_ROOT)
    limited_settings = replace(
        Settings(),
        sample_daily_execution_limit=1,
        sample_rate_limit_requests=10,
    )
    async with AsyncClient(
        transport=ASGITransport(
            app=create_app(settings=limited_settings, evaluation_runner=runner)
        ),
        base_url="http://test",
    ) as client:
        first = await client.post("/api/v1/sample/runs", json={})
        exhausted = await client.post("/api/v1/sample/runs", json={"split_seed": 7})

    assert first.status_code == 200
    assert exhausted.status_code == 429
    assert exhausted.json() == {"detail": "Public sample daily execution budget reached"}

    disabled_settings = replace(Settings(), public_sample_enabled=False)
    async with AsyncClient(
        transport=ASGITransport(
            app=create_app(settings=disabled_settings, evaluation_runner=runner)
        ),
        base_url="http://test",
    ) as client:
        disabled = await client.post("/api/v1/sample/runs", json={})

    assert disabled.status_code == 503
    assert disabled.json() == {"detail": "Public sample is temporarily paused"}
