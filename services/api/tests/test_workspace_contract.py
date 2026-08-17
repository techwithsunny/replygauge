import pytest
from httpx import ASGITransport, AsyncClient
from resolvelab_api.main import create_app
from resolvelab_worker.health import health_payload


@pytest.mark.integration
@pytest.mark.anyio
async def test_services_share_the_bootstrap_health_shape() -> None:
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://test"
    ) as client:
        api_payload = (await client.get("/health/live")).json()
    worker_payload = health_payload()

    assert set(api_payload) == set(worker_payload)
    assert api_payload["dependencies"] == worker_payload["dependencies"] == []
    assert api_payload["status"] == worker_payload["status"] == "ok"
