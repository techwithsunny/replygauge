from collections.abc import Awaitable, Callable
from typing import Literal

import pytest
from httpx import ASGITransport, AsyncClient
from resolvelab_api.config import Settings
from resolvelab_api.health import DependencyHealth
from resolvelab_api.main import create_app


def _probe_with(
    dependency_status: Literal["available", "unavailable"],
) -> Callable[[Settings], Awaitable[tuple[DependencyHealth, ...]]]:
    async def probe(_: Settings) -> tuple[DependencyHealth, ...]:
        return (
            DependencyHealth(name="postgres", status=dependency_status),
            DependencyHealth(name="temporal", status="available"),
            DependencyHealth(name="object_store", status="available"),
        )

    return probe


@pytest.mark.anyio
async def test_liveness_is_small_and_privacy_safe() -> None:
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://test"
    ) as client:
        response = await client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {
        "dependencies": [],
        "service": "api",
        "status": "ok",
        "version": "0.1.0",
    }


@pytest.mark.anyio
async def test_readiness_reports_available_dependencies() -> None:
    async with AsyncClient(
        transport=ASGITransport(app=create_app(dependency_probe=_probe_with("available"))),
        base_url="http://test",
    ) as client:
        response = await client.get("/health/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert {item["status"] for item in response.json()["dependencies"]} == {"available"}


@pytest.mark.anyio
async def test_readiness_degrades_without_leaking_connection_details() -> None:
    settings = Settings(postgres_host="private-db.internal")
    async with AsyncClient(
        transport=ASGITransport(
            app=create_app(settings=settings, dependency_probe=_probe_with("unavailable"))
        ),
        base_url="http://test",
    ) as client:
        response = await client.get("/health/ready")
    serialized = response.text

    assert response.status_code == 503
    assert response.json()["status"] == "degraded"
    assert "private-db.internal" not in serialized
    assert "5432" not in serialized
