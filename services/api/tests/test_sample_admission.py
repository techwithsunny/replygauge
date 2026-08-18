"""Public sample caching and privacy-safe rate-limit tests."""

from datetime import UTC, datetime, timedelta

import pytest
from resolvelab_api.evaluation import (
    InMemorySampleAdmissionStore,
    InProcessEvaluationRunner,
    SampleRateLimitExceeded,
    SampleRunRequest,
    SampleRunService,
)


class CountingRunner:
    def __init__(self) -> None:
        self._runner = InProcessEvaluationRunner()
        self.calls = 0

    def run_sample(self, request: SampleRunRequest):  # type: ignore[no-untyped-def]
        self.calls += 1
        return self._runner.run_sample(request)


def test_identical_sample_requests_are_computed_once() -> None:
    runner = CountingRunner()
    store = InMemorySampleAdmissionStore()
    service = SampleRunService(
        runner=runner,
        store=store,
        hash_salt="synthetic-test-salt",
        request_limit=5,
    )

    first = service.run(SampleRunRequest(), client_identity="192.0.2.10")
    repeated = service.run(SampleRunRequest(), client_identity="192.0.2.10")

    assert first.cached is False
    assert repeated.cached is True
    assert repeated.report == first.report
    assert runner.calls == 1
    assert all("192.0.2.10" not in key[0] for key in store._buckets)


def test_rate_limit_returns_a_safe_retry_delay_and_never_runs_provider_work() -> None:
    now = datetime(2026, 8, 18, 12, 0, 5, tzinfo=UTC)
    runner = CountingRunner()
    service = SampleRunService(
        runner=runner,
        store=InMemorySampleAdmissionStore(),
        hash_salt="synthetic-test-salt",
        request_limit=1,
        window_seconds=60,
        clock=lambda: now,
    )

    service.run(SampleRunRequest(), client_identity="198.51.100.20")
    with pytest.raises(SampleRateLimitExceeded) as rejected:
        service.run(SampleRunRequest(split_seed=7), client_identity="198.51.100.20")

    assert rejected.value.retry_after_seconds == 55
    assert runner.calls == 1


def test_expired_sample_cache_is_recomputed() -> None:
    current = datetime(2026, 8, 18, 12, 0, tzinfo=UTC)
    runner = CountingRunner()
    service = SampleRunService(
        runner=runner,
        store=InMemorySampleAdmissionStore(),
        hash_salt="synthetic-test-salt",
        request_limit=5,
        cache_seconds=60,
        clock=lambda: current,
    )
    service.run(SampleRunRequest(), client_identity="203.0.113.30")
    current += timedelta(seconds=61)

    refreshed = service.run(SampleRunRequest(), client_identity="203.0.113.30")

    assert refreshed.cached is False
    assert runner.calls == 2
