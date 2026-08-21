"""Closed launch-event endpoint and admission coverage."""

from dataclasses import replace
from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from resolvelab_api.config import Settings
from resolvelab_api.evaluation import InMemorySampleAdmissionStore
from resolvelab_api.launch_events import LaunchEventRateLimitExceeded, LaunchEventService
from resolvelab_api.main import create_app
from resolvelab_contracts import LaunchEventContract
from resolvelab_worker.telemetry import Telemetry


def test_launch_event_service_hashes_client_identity_and_enforces_limit() -> None:
    store = InMemorySampleAdmissionStore()
    telemetry = Telemetry.create(service_name="resolvelab-test", environment="test")
    service = LaunchEventService(
        store=store,
        telemetry=telemetry,
        hash_salt="synthetic-launch-event-salt",
        request_limit=1,
        window_seconds=60,
        clock=lambda: datetime(2026, 8, 22, 12, 0, 5, tzinfo=UTC),
    )
    event = LaunchEventContract(
        contract_version="1.0.0",
        event_name="brief_exported",
        rating=None,
    )

    service.record(event, client_identity="192.0.2.70")
    with pytest.raises(LaunchEventRateLimitExceeded) as rejected:
        service.record(event, client_identity="192.0.2.70")

    assert rejected.value.retry_after_seconds == 55
    assert all("192.0.2.70" not in key[0] for key in store._buckets)
    telemetry.shutdown()


@pytest.mark.anyio
async def test_launch_event_endpoint_accepts_only_closed_contract_and_rate_limits() -> None:
    store = InMemorySampleAdmissionStore()
    reader = InMemoryMetricReader()
    telemetry = Telemetry.create(
        service_name="resolvelab-api-test",
        environment="test",
        metric_reader=reader,
    )
    settings = replace(
        Settings(),
        launch_event_rate_limit_requests=1,
        trust_proxy_headers=True,
    )
    app = create_app(
        settings=settings,
        sample_admission_store=store,
        telemetry=telemetry,
    )
    headers = {"X-Forwarded-For": "198.51.100.17"}
    payload = {
        "contract_version": "1.0.0",
        "event_name": "usefulness_rated",
        "rating": "yes",
    }

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        accepted = await client.post("/api/v1/product-events", json=payload, headers=headers)
        limited = await client.post("/api/v1/product-events", json=payload, headers=headers)
        rejected = await client.post(
            "/api/v1/product-events",
            json={**payload, "filename": "private.csv"},
            headers={"X-Forwarded-For": "198.51.100.18"},
        )

    assert accepted.status_code == 202
    assert accepted.headers["cache-control"] == "no-store"
    assert limited.status_code == 429
    assert 1 <= int(limited.headers["retry-after"]) <= 60
    assert rejected.status_code == 422
    metrics = reader.get_metrics_data().resource_metrics[0].scope_metrics[0].metrics
    product_metric = next(
        metric for metric in metrics if metric.name == "resolvelab.product.event.count"
    )
    assert [dict(point.attributes) for point in product_metric.data.data_points] == [
        {
            "resolvelab.product.event.name": "usefulness_rated",
            "resolvelab.product.event.rating": "yes",
        }
    ]
    telemetry.shutdown()
