"""FastAPI application factory."""

from fastapi import FastAPI, Response, status

from .config import Settings
from .evaluation import (
    EvaluationRunner,
    InProcessEvaluationRunner,
    SampleEvaluationReport,
    SampleRunRequest,
)
from .health import DependencyProbe, HealthResponse, probe_dependencies


def create_app(
    *,
    settings: Settings | None = None,
    dependency_probe: DependencyProbe = probe_dependencies,
    evaluation_runner: EvaluationRunner | None = None,
) -> FastAPI:
    resolved_settings = settings or Settings.from_environment()
    resolved_evaluation_runner = evaluation_runner or InProcessEvaluationRunner()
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

    @app.post(
        "/api/v1/sample-runs",
        response_model=SampleEvaluationReport,
        status_code=status.HTTP_200_OK,
        tags=["evaluation"],
        summary="Run the deterministic synthetic baseline",
    )
    def create_sample_run(request: SampleRunRequest) -> SampleEvaluationReport:
        return resolved_evaluation_runner.run_sample(request)

    return app


app = create_app()
