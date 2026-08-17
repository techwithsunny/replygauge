"""FastAPI application factory."""

from fastapi import FastAPI, Response, status

from .config import Settings
from .health import DependencyProbe, HealthResponse, probe_dependencies


def create_app(
    *,
    settings: Settings | None = None,
    dependency_probe: DependencyProbe = probe_dependencies,
) -> FastAPI:
    resolved_settings = settings or Settings.from_environment()
    app = FastAPI(
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
        title="ResolveLab API",
        version="0.1.0",
    )

    @app.get("/health/live", response_model=HealthResponse, tags=["health"])
    async def liveness() -> HealthResponse:
        return HealthResponse(status="ok")

    @app.get("/health/ready", response_model=HealthResponse, tags=["health"])
    async def readiness(response: Response) -> HealthResponse:
        dependencies = await dependency_probe(resolved_settings)
        is_ready = all(item.status == "available" for item in dependencies)
        if not is_ready:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return HealthResponse(
            dependencies=dependencies,
            status="ok" if is_ready else "degraded",
        )

    return app


app = create_app()
