from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from resolvelab_api.main import create_app
from resolvelab_api.model_gateway import (
    CategoryNameInput,
    DeterministicFakeProvider,
    GatewayRequest,
    InMemoryGatewayRepository,
    ModelGateway,
    ModelOperation,
)
from resolvelab_worker.privacy import DeterministicPrivacyService
from resolvelab_worker.telemetry import Telemetry


@pytest.mark.anyio
async def test_http_span_uses_route_template_and_excludes_request_content() -> None:
    exporter = InMemorySpanExporter()
    telemetry = Telemetry.create(service_name="resolvelab-api-test", environment="test")
    telemetry.tracer_provider.add_span_processor(SimpleSpanProcessor(exporter))
    app = create_app(telemetry=telemetry)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/health/live?email=synthetic-canary@example.test")

    assert response.status_code == 200
    spans = exporter.get_finished_spans()
    http_span = next(span for span in spans if span.name == "http.server.request")
    assert dict(http_span.attributes or {}) == {
        "http.request.method": "GET",
        "http.response.status_code": 200,
        "http.route": "/health/live",
    }
    assert "synthetic-canary@example.test" not in repr(spans)
    telemetry.shutdown()


def test_model_span_contains_aggregate_usage_but_no_prompt_or_input() -> None:
    exporter = InMemorySpanExporter()
    telemetry = Telemetry.create(service_name="resolvelab-api-test", environment="test")
    telemetry.tracer_provider.add_span_processor(SimpleSpanProcessor(exporter))
    gateway = ModelGateway(
        repository=InMemoryGatewayRepository(),
        privacy_service=DeterministicPrivacyService({}),
        provider=DeterministicFakeProvider(),
        telemetry=telemetry,
        telemetry_hash_salt="test-only-telemetry-salt",
    )

    result = gateway.execute(
        GatewayRequest(
            workspace_id=UUID("10000000-0000-4000-8000-000000000001"),
            run_id=UUID("20000000-0000-4000-8000-000000000002"),
            activity_id="category-name",
            operation=ModelOperation.CATEGORY_NAME,
            input=CategoryNameInput(
                category_id=UUID("30000000-0000-4000-8000-000000000003"),
                training_terms=["integration", "configuration"],
            ),
        )
    )

    span = next(
        item for item in exporter.get_finished_spans() if item.name == "model.gateway.execute"
    )
    attributes = dict(span.attributes or {})
    assert attributes["model.input.tokens"] == result.usage.input_tokens
    assert attributes["model.output.tokens"] == result.usage.output_tokens
    assert len(str(attributes["resolvelab.workspace.hash"])) == 24
    assert not {"prompt", "input", "ticket.text", "workspace_id"} & set(attributes)
    assert "integration" not in repr(span)
    telemetry.shutdown()
