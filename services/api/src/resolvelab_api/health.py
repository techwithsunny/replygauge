"""Privacy-safe service readiness checks."""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Literal

from pydantic import BaseModel, ConfigDict

from .config import Settings


class DependencyHealth(BaseModel):
    """A safe dependency result without addresses or error details."""

    model_config = ConfigDict(extra="forbid")

    name: str
    status: Literal["available", "unavailable"]


class HealthResponse(BaseModel):
    """Shared infrastructure health response."""

    model_config = ConfigDict(extra="forbid")

    dependencies: tuple[DependencyHealth, ...] = ()
    service: Literal["api"] = "api"
    status: Literal["ok", "degraded"]
    version: str = "0.1.0"


DependencyProbe = Callable[[Settings], Awaitable[tuple[DependencyHealth, ...]]]


async def probe_dependencies(settings: Settings) -> tuple[DependencyHealth, ...]:
    """Probe only network reachability and return redacted component names."""

    return tuple(
        await asyncio.gather(
            _probe_tcp("postgres", settings.postgres_host, settings.postgres_port),
            _probe_tcp("temporal", settings.temporal_host, settings.temporal_port),
            _probe_tcp("object_store", settings.s3_host, settings.s3_port),
        )
    )


async def _probe_tcp(name: str, host: str, port: int) -> DependencyHealth:
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=1.0)
        del reader
        writer.close()
        await writer.wait_closed()
    except (OSError, TimeoutError):
        return DependencyHealth(name=name, status="unavailable")

    return DependencyHealth(name=name, status="available")
