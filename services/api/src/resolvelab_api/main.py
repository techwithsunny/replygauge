"""FastAPI application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .auth import AuthenticatedSubject, InvalidAccessToken, JwksTokenVerifier, TokenVerifier
from .config import Settings
from .evaluation import (
    EvaluationRunner,
    InProcessEvaluationRunner,
    SampleEvaluationReport,
    SampleRunRequest,
)
from .health import DependencyProbe, HealthResponse, probe_dependencies
from .workspaces import (
    DatasetResponse,
    PostgresWorkspaceRepository,
    RunResponse,
    WorkspaceRepository,
    WorkspaceResponse,
)


def create_app(
    *,
    settings: Settings | None = None,
    dependency_probe: DependencyProbe = probe_dependencies,
    evaluation_runner: EvaluationRunner | None = None,
    token_verifier: TokenVerifier | None = None,
    workspace_repository: WorkspaceRepository | None = None,
) -> FastAPI:
    resolved_settings = settings or Settings.from_environment()
    resolved_evaluation_runner = evaluation_runner or InProcessEvaluationRunner()
    resolved_token_verifier = token_verifier or JwksTokenVerifier(
        audience=resolved_settings.auth_audience,
        issuer=resolved_settings.auth_issuer,
        jwks_url=resolved_settings.auth_jwks_url,
    )
    resolved_workspace_repository = workspace_repository or PostgresWorkspaceRepository(
        resolved_settings.database_url
    )
    bearer = HTTPBearer(auto_error=False)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        resolved_workspace_repository.close()

    app = FastAPI(
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
        title="ResolveLab API",
        version="0.1.0",
        lifespan=lifespan,
    )

    def authenticated_subject(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> AuthenticatedSubject:
        if credentials is None or len(credentials.credentials) > 8192:
            raise _authentication_required()
        try:
            return resolved_token_verifier.verify(credentials.credentials)
        except InvalidAccessToken:
            raise _authentication_required() from None

    def current_workspace(
        subject: Annotated[AuthenticatedSubject, Depends(authenticated_subject)],
    ) -> WorkspaceResponse:
        return resolved_workspace_repository.ensure_for_owner(subject.subject)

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
        "/api/v1/sample/runs",
        response_model=SampleEvaluationReport,
        status_code=status.HTTP_200_OK,
        tags=["evaluation"],
        summary="Run the deterministic synthetic baseline",
    )
    def create_sample_run(request: SampleRunRequest) -> SampleEvaluationReport:
        return resolved_evaluation_runner.run_sample(request)

    @app.get(
        "/api/v1/workspaces/current",
        response_model=WorkspaceResponse,
        tags=["workspaces"],
    )
    def get_current_workspace(
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> WorkspaceResponse:
        return workspace

    @app.get(
        "/api/v1/datasets/{dataset_id}",
        response_model=DatasetResponse,
        tags=["datasets"],
    )
    def get_dataset(
        dataset_id: UUID,
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> DatasetResponse:
        dataset = resolved_workspace_repository.get_dataset(workspace.workspace_id, dataset_id)
        if dataset is None:
            raise _resource_not_found()
        return dataset

    @app.get(
        "/api/v1/runs/{run_id}",
        response_model=RunResponse,
        tags=["runs"],
    )
    def get_run(
        run_id: UUID,
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> RunResponse:
        run = resolved_workspace_repository.get_run(workspace.workspace_id, run_id)
        if run is None:
            raise _resource_not_found()
        return run

    return app


def _authentication_required() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _resource_not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Resource not found",
    )


app = create_app()
