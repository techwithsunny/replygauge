import json

import pytest
from httpx import ASGITransport, AsyncClient
from resolvelab_api.failure_lab import FailureScenario, run_failure_scenario
from resolvelab_api.main import create_app


@pytest.mark.parametrize(
    ("scenario", "attempts", "terminal", "fallback"),
    [
        (FailureScenario.DEPENDENCY_UNAVAILABLE, 3, "completed_with_warnings", "partial_results"),
        (FailureScenario.MALFORMED_JSON, 2, "completed_with_warnings", "human_review"),
        (FailureScenario.TIMEOUT, 2, "completed_with_warnings", "human_review"),
        (FailureScenario.RATE_LIMIT, 3, "completed_with_warnings", "partial_results"),
        (FailureScenario.INSUFFICIENT_CONFIDENCE, 1, "completed_with_warnings", "human_review"),
        (FailureScenario.STORAGE_ERROR, 3, "failed", "fail_run"),
        (FailureScenario.WORKER_TERMINATION, 2, "completed", "resume"),
    ],
)
def test_scenario_retry_fallback_and_terminal_policy(
    scenario: FailureScenario,
    attempts: int,
    terminal: str,
    fallback: str,
) -> None:
    report = run_failure_scenario(scenario)

    assert report.injected is True
    assert report.synthetic_only is True
    assert len(report.trace) == attempts
    assert report.expected_terminal_state == terminal
    assert report.trace[-1].fallback == fallback
    assert all(step.attempt == index for index, step in enumerate(report.trace, start=1))
    assert all(step.delay_after_ms <= 2_000 for step in report.trace)


def test_worker_termination_resumes_without_duplicate_result() -> None:
    report = run_failure_scenario(FailureScenario.WORKER_TERMINATION)

    assert [step.status for step in report.trace] == ["retrying", "succeeded"]
    assert report.trace[-1].outcome == "resumed_without_duplicate"


@pytest.mark.anyio
async def test_public_endpoint_accepts_only_named_scenarios_and_exports_no_content() -> None:
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/api/v1/sample/failure-scenarios/timeout")
        rejected = await client.post(
            "/api/v1/sample/failure-scenarios/synthetic-canary@example.test"
        )

    serialized = json.dumps(response.json(), sort_keys=True)
    assert response.status_code == 200
    assert rejected.status_code == 422
    assert "synthetic-canary@example.test" not in serialized
    assert not {"ticket", "prompt", "filename", "object_key", "exception_message"} & set(
        response.json()
    )
