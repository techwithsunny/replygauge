"""FastAPI application factory."""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from ipaddress import ip_address
from typing import Annotated
from uuid import NAMESPACE_URL, UUID, uuid5

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from resolvelab_contracts import LaunchEventContract
from resolvelab_worker.categories import (
    EMBEDDING_VERSION,
    CategoryPipeline,
    category_analysis_id,
)
from resolvelab_worker.opportunities import score_opportunities as calculate_opportunities
from resolvelab_worker.privacy import PresidioPrivacyService, PrivacyService, redact_csv
from resolvelab_worker.telemetry import Telemetry, safe_attributes

from .ai_consent import (
    CONSENT_VERSION,
    AiConsentRepository,
    AiConsentRequest,
    AiConsentResponse,
    ConsentedDataset,
    PostgresAiConsentRepository,
)
from .auth import AuthenticatedSubject, InvalidAccessToken, JwksTokenVerifier, TokenVerifier
from .categories import (
    CategoryAnalysisRequest,
    CategoryAnalysisResponse,
    CategoryRepository,
    DatasetDeleted,
    PostgresCategoryRepository,
    analysis_response,
)
from .config import Settings
from .datasets import DatasetRepository, PostgresDatasetRepository
from .draft_decisions import (
    DraftDecisionRepository,
    DraftDecisionRequest,
    DraftDecisionResponse,
    DraftGenerator,
    GatewayDraftGenerator,
    PostgresDraftDecisionRepository,
)
from .draft_workflow import DraftRun, run_draft_workflow
from .evaluation import (
    EvaluationRunner,
    InMemorySampleAdmissionStore,
    InProcessEvaluationRunner,
    PostgresSampleAdmissionStore,
    SampleAdmissionStore,
    SampleDailyBudgetExceeded,
    SampleEvaluationReport,
    SamplePublicDemoDisabled,
    SampleRateLimitExceeded,
    SampleRunRequest,
    SampleRunService,
)
from .evidence import (
    CitationVerificationRequest,
    CitationVerificationResponse,
    EvidencePackResponse,
    EvidenceRepository,
    EvidenceRetrievalRequest,
    PostgresEvidenceRepository,
    retrieve_evidence,
    verify_citations,
)
from .export_delivery import SampleExportArtifact, deliver_sample_export
from .failure_lab import FailureLabReport, FailureScenario, run_failure_scenario
from .health import DependencyProbe, HealthResponse, probe_dependencies
from .held_out_evaluation import (
    DeterministicRuleReplyJudge,
    HeldOutEvaluationRepository,
    HeldOutEvaluationRequest,
    HeldOutEvaluationResponse,
    PostgresHeldOutEvaluationRepository,
    ReplyJudge,
    evaluate_held_out,
)
from .implementation_brief import generate_implementation_brief
from .ingestion import (
    MAXIMUM_UPLOAD_BYTES,
    RAW_DELETE_DEADLINE_HOURS,
    UPLOAD_REQUEST_LIFETIME_SECONDS,
    CsvValidationRequest,
    CsvValidationResponse,
    UploadIntentRequest,
    UploadIntentResponse,
    UploadLimits,
    validate_csv,
)
from .launch_events import LaunchEventRateLimitExceeded, LaunchEventService
from .model_gateway import (
    DeterministicFakeProvider,
    ModelBudgetExceeded,
    ModelGateway,
    ModelGatewayError,
    ModelProvider,
    PostgresBudgetLedger,
    PostgresGatewayRepository,
)
from .n8n_export import generate_n8n_workflow
from .object_storage import MinioObjectStore, ObjectNotFound, ObjectStore
from .opportunities import (
    OpportunityRepository,
    OpportunityScoringRequest,
    OpportunityScoringResponse,
    PostgresOpportunityRepository,
    scoring_response,
)
from .privacy import (
    PrivacyApprovalRequest,
    PrivacyApprovalResponse,
    PrivacyPreviewExample,
    PrivacyScanRequest,
    PrivacyScanResponse,
)
from .request_admission import PrivateRequestAdmissionService, PrivateRequestLimitExceeded
from .retention import DatasetDeletionResponse
from .workflow_candidates import (
    DeterministicWorkflowProposalProvider,
    InvalidWorkflowCandidate,
    PostgresWorkflowCandidateRepository,
    WorkflowCandidateRepository,
    WorkflowCandidateRequest,
    WorkflowCandidateResponse,
    WorkflowProposalProvider,
    candidate_generation_id,
    generate_candidates,
)
from .workspaces import (
    DatasetResponse,
    PostgresWorkspaceRepository,
    RunResponse,
    WorkspaceRepository,
    WorkspaceResponse,
)

# The most one draft call may reserve, both attempts included. It fits about 40 KB of prompt.
CLAUDE_CALL_BUDGET_USD = 0.50


def _model_provider(settings: Settings) -> ModelProvider:
    if settings.model_provider == "anthropic" and settings.anthropic_api_key is not None:
        # Loaded only when chosen, so the default setup never imports a model SDK.
        from .model_gateway.claude_provider import ClaudeProvider

        return ClaudeProvider(settings.anthropic_api_key)
    # Recording is for tests. In a running API it would hold every prompt in memory.
    return DeterministicFakeProvider(record_requests=False)


def create_app(
    *,
    settings: Settings | None = None,
    dependency_probe: DependencyProbe = probe_dependencies,
    evaluation_runner: EvaluationRunner | None = None,
    token_verifier: TokenVerifier | None = None,
    workspace_repository: WorkspaceRepository | None = None,
    dataset_repository: DatasetRepository | None = None,
    category_repository: CategoryRepository | None = None,
    category_pipeline: CategoryPipeline | None = None,
    opportunity_repository: OpportunityRepository | None = None,
    workflow_candidate_repository: WorkflowCandidateRepository | None = None,
    workflow_proposal_provider: WorkflowProposalProvider | None = None,
    evidence_repository: EvidenceRepository | None = None,
    ai_consent_repository: AiConsentRepository | None = None,
    draft_decision_repository: DraftDecisionRepository | None = None,
    draft_generator: DraftGenerator | None = None,
    held_out_evaluation_repository: HeldOutEvaluationRepository | None = None,
    reply_judge: ReplyJudge | None = None,
    object_store: ObjectStore | None = None,
    privacy_service: PrivacyService | None = None,
    sample_admission_store: SampleAdmissionStore | None = None,
    telemetry: Telemetry | None = None,
) -> FastAPI:
    resolved_settings = settings or Settings.from_environment()
    resolved_telemetry = telemetry or Telemetry.create(
        service_name="resolvelab-api",
        environment=resolved_settings.environment,
        endpoint=resolved_settings.otel_exporter_otlp_endpoint,
    )
    resolved_evaluation_runner = evaluation_runner or InProcessEvaluationRunner()
    resolved_sample_admission_store = sample_admission_store or (
        InMemorySampleAdmissionStore()
        if evaluation_runner is not None or workspace_repository is not None
        else PostgresSampleAdmissionStore(resolved_settings.database_url)
    )
    resolved_sample_run_service = SampleRunService(
        runner=resolved_evaluation_runner,
        store=resolved_sample_admission_store,
        hash_salt=resolved_settings.rate_limit_hash_salt,
        request_limit=resolved_settings.sample_rate_limit_requests,
        window_seconds=resolved_settings.sample_rate_limit_window_seconds,
        cache_seconds=resolved_settings.sample_cache_seconds,
        daily_execution_limit=resolved_settings.sample_daily_execution_limit,
        enabled=resolved_settings.public_sample_enabled,
    )
    resolved_private_admission = PrivateRequestAdmissionService(
        store=resolved_sample_admission_store,
        hash_salt=resolved_settings.rate_limit_hash_salt,
        ip_request_limit=resolved_settings.private_ip_rate_limit_requests,
        workspace_request_limit=resolved_settings.private_workspace_rate_limit_requests,
        window_seconds=resolved_settings.private_rate_limit_window_seconds,
    )
    resolved_launch_events = LaunchEventService(
        store=resolved_sample_admission_store,
        telemetry=resolved_telemetry,
        hash_salt=resolved_settings.rate_limit_hash_salt,
        request_limit=resolved_settings.launch_event_rate_limit_requests,
        window_seconds=resolved_settings.launch_event_rate_limit_window_seconds,
    )
    resolved_token_verifier = token_verifier or JwksTokenVerifier(
        audience=resolved_settings.auth_audience,
        issuer=resolved_settings.auth_issuer,
        jwks_url=resolved_settings.auth_jwks_url,
    )
    resolved_workspace_repository = workspace_repository or PostgresWorkspaceRepository(
        resolved_settings.database_url
    )
    resolved_dataset_repository = dataset_repository or PostgresDatasetRepository(
        resolved_settings.database_url
    )
    resolved_category_repository = category_repository or PostgresCategoryRepository(
        resolved_settings.database_url
    )
    resolved_category_pipeline = category_pipeline or CategoryPipeline()
    resolved_opportunity_repository = opportunity_repository or PostgresOpportunityRepository(
        resolved_settings.database_url
    )
    resolved_workflow_candidate_repository = (
        workflow_candidate_repository
        or PostgresWorkflowCandidateRepository(resolved_settings.database_url)
    )
    resolved_workflow_proposal_provider = (
        workflow_proposal_provider or DeterministicWorkflowProposalProvider()
    )
    resolved_privacy_service = privacy_service or PresidioPrivacyService()
    resolved_evidence_repository = evidence_repository or PostgresEvidenceRepository(
        resolved_settings.database_url
    )
    resolved_draft_decision_repository = (
        draft_decision_repository or PostgresDraftDecisionRepository(resolved_settings.database_url)
    )
    resolved_ai_consent_repository = ai_consent_repository or PostgresAiConsentRepository(
        resolved_settings.database_url
    )

    def has_ai_consent(workspace_id: UUID, dataset_id: UUID, approved_at: datetime) -> bool:
        current = resolved_ai_consent_repository.state(workspace_id, dataset_id)
        return current.granted_at is not None and current.approved_at == approved_at

    claude_enabled = resolved_settings.model_provider == "anthropic"
    resolved_draft_generator: DraftGenerator
    if draft_generator is None:
        gateway_repository = PostgresGatewayRepository(resolved_settings.database_url)

        def build_gateway(provider: ModelProvider) -> ModelGateway:
            return ModelGateway(
                repository=gateway_repository,
                privacy_service=resolved_privacy_service,
                provider=provider,
                budget_ledger=PostgresBudgetLedger(
                    resolved_settings.database_url,
                    site_daily_limit_usd=resolved_settings.model_site_daily_limit_usd,
                    telemetry=resolved_telemetry,
                    telemetry_hash_salt=resolved_settings.telemetry_hash_salt,
                ),
                has_consent=has_ai_consent,
                telemetry=resolved_telemetry,
                telemetry_hash_salt=resolved_settings.telemetry_hash_salt,
            )

        resolved_draft_generator = GatewayDraftGenerator(
            build_gateway(_model_provider(resolved_settings)),
            gateway_repository,
            budget_limit_usd=CLAUDE_CALL_BUDGET_USD if claude_enabled else 0,
            # Used for every dataset nobody agreed to send.
            local_gateway=build_gateway(DeterministicFakeProvider(record_requests=False)),
        )
    else:
        resolved_draft_generator = draft_generator
    resolved_held_out_evaluation_repository = (
        held_out_evaluation_repository
        or PostgresHeldOutEvaluationRepository(resolved_settings.database_url)
    )
    resolved_reply_judge = reply_judge or DeterministicRuleReplyJudge()
    resolved_object_store = object_store or MinioObjectStore(
        resolved_settings, telemetry=resolved_telemetry
    )
    bearer = HTTPBearer(auto_error=False)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        resolved_sample_run_service.close()
        resolved_reply_judge.close()
        resolved_held_out_evaluation_repository.close()
        resolved_draft_generator.close()
        resolved_draft_decision_repository.close()
        resolved_ai_consent_repository.close()
        resolved_evidence_repository.close()
        resolved_workflow_candidate_repository.close()
        resolved_opportunity_repository.close()
        resolved_category_repository.close()
        resolved_dataset_repository.close()
        resolved_workspace_repository.close()
        resolved_telemetry.shutdown()

    app = FastAPI(
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
        title="ReplyGauge API",
        version="0.1.0",
        lifespan=lifespan,
    )

    @app.exception_handler(ModelGatewayError)
    async def model_call_failed(_request: Request, error: Exception) -> JSONResponse:
        if isinstance(error, ModelBudgetExceeded):
            return JSONResponse(
                {"detail": "The AI model budget for this work is used up"},
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            )
        return JSONResponse(
            {"detail": "The AI model could not draft a reply."},
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    @app.middleware("http")
    async def record_http_request(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        with resolved_telemetry.measured_span(
            "http.server.request",
            {"http.request.method": request.method},
            kind="http",
        ) as span:
            response = await call_next(request)
            route = request.scope.get("route")
            route_template = getattr(route, "path", "unmatched")
            span.set_attributes(
                safe_attributes(
                    {
                        "http.route": route_template,
                        "http.response.status_code": response.status_code,
                    }
                )
            )
            return response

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
        request: Request,
        subject: Annotated[AuthenticatedSubject, Depends(authenticated_subject)],
    ) -> WorkspaceResponse:
        workspace = resolved_workspace_repository.ensure_for_owner(subject.subject)
        try:
            resolved_private_admission.admit(
                client_identity=_client_identity(
                    request,
                    trust_proxy_headers=resolved_settings.trust_proxy_headers,
                ),
                workspace_id=workspace.workspace_id,
            )
        except PrivateRequestLimitExceeded as error:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Private workspace request limit reached",
                headers={"Retry-After": str(error.retry_after_seconds)},
            ) from error
        return workspace

    def verified_subject(
        subject: Annotated[AuthenticatedSubject, Depends(authenticated_subject)],
    ) -> AuthenticatedSubject:
        if not subject.email_verified:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Verify your email before uploading data",
            )
        return subject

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
    def create_sample_run(
        request: SampleRunRequest,
        http_request: Request,
        response: Response,
    ) -> SampleEvaluationReport:
        client_identity = _client_identity(
            http_request,
            trust_proxy_headers=resolved_settings.trust_proxy_headers,
        )
        resolved_telemetry.record_product_event("sample_started")
        try:
            result = resolved_sample_run_service.run(
                request,
                client_identity=client_identity,
            )
        except SampleRateLimitExceeded as error:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Sample run rate limit reached",
                headers={"Retry-After": str(error.retry_after_seconds)},
            ) from error
        except SampleDailyBudgetExceeded as error:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Public sample daily execution budget reached",
                headers={"Retry-After": str(error.retry_after_seconds)},
            ) from error
        except SamplePublicDemoDisabled as error:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Public sample is temporarily paused",
            ) from error
        response.headers["X-ReplyGauge-Sample-Cache"] = "hit" if result.cached else "miss"
        resolved_telemetry.record_product_event("sample_completed")
        return result.report

    @app.post(
        "/api/v1/product-events",
        status_code=status.HTTP_202_ACCEPTED,
        tags=["telemetry"],
        summary="Record an allowlisted aggregate product event",
    )
    def create_product_event(
        event: LaunchEventContract,
        http_request: Request,
        response: Response,
    ) -> None:
        try:
            resolved_launch_events.record(
                event,
                client_identity=_client_identity(
                    http_request,
                    trust_proxy_headers=resolved_settings.trust_proxy_headers,
                ),
            )
        except LaunchEventRateLimitExceeded as error:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Launch event rate limit reached",
                headers={"Retry-After": str(error.retry_after_seconds)},
            ) from error
        response.headers["Cache-Control"] = "no-store"

    @app.post(
        "/api/v1/sample/exports/brief",
        response_model=SampleExportArtifact,
        status_code=status.HTTP_200_OK,
        tags=["exports"],
        summary="Generate an aggregate-only sample implementation brief",
    )
    def create_sample_implementation_brief(
        request: SampleRunRequest,
        http_request: Request,
        response: Response,
    ) -> SampleExportArtifact:
        client_identity = _client_identity(
            http_request,
            trust_proxy_headers=resolved_settings.trust_proxy_headers,
        )
        try:
            result = resolved_sample_run_service.run(
                request,
                client_identity=client_identity,
            )
        except SampleRateLimitExceeded as error:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Sample run rate limit reached",
                headers={"Retry-After": str(error.retry_after_seconds)},
            ) from error
        except SampleDailyBudgetExceeded as error:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Public sample daily execution budget reached",
                headers={"Retry-After": str(error.retry_after_seconds)},
            ) from error
        except SamplePublicDemoDisabled as error:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Public sample is temporarily paused",
            ) from error
        response.headers["X-ReplyGauge-Sample-Cache"] = "hit" if result.cached else "miss"
        return deliver_sample_export(generate_implementation_brief(result.report))

    @app.post(
        "/api/v1/sample/exports/n8n",
        response_model=SampleExportArtifact,
        status_code=status.HTTP_200_OK,
        tags=["exports"],
        summary="Generate a disabled sample n8n implementation template",
    )
    def create_sample_n8n_template(
        request: SampleRunRequest,
        http_request: Request,
        response: Response,
    ) -> SampleExportArtifact:
        client_identity = _client_identity(
            http_request,
            trust_proxy_headers=resolved_settings.trust_proxy_headers,
        )
        try:
            result = resolved_sample_run_service.run(
                request,
                client_identity=client_identity,
            )
        except SampleRateLimitExceeded as error:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Sample run rate limit reached",
                headers={"Retry-After": str(error.retry_after_seconds)},
            ) from error
        except SampleDailyBudgetExceeded as error:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Public sample daily execution budget reached",
                headers={"Retry-After": str(error.retry_after_seconds)},
            ) from error
        except SamplePublicDemoDisabled as error:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Public sample is temporarily paused",
            ) from error
        response.headers["X-ReplyGauge-Sample-Cache"] = "hit" if result.cached else "miss"
        return deliver_sample_export(generate_n8n_workflow(result.report))

    @app.post(
        "/api/v1/sample/failure-scenarios/{scenario}",
        response_model=FailureLabReport,
        status_code=status.HTTP_200_OK,
        tags=["evaluation"],
        summary="Run a deterministic synthetic failure scenario",
    )
    def create_failure_scenario(scenario: FailureScenario) -> FailureLabReport:
        return run_failure_scenario(scenario)

    @app.get(
        "/api/v1/workspaces/current",
        response_model=WorkspaceResponse,
        tags=["workspaces"],
    )
    def get_current_workspace(
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> WorkspaceResponse:
        return workspace

    @app.post(
        "/api/v1/datasets/upload-url",
        response_model=UploadIntentResponse,
        status_code=status.HTTP_201_CREATED,
        tags=["datasets"],
        summary="Create a policy-constrained private CSV upload",
    )
    def create_upload_url(
        request: UploadIntentRequest,
        subject: Annotated[AuthenticatedSubject, Depends(verified_subject)],
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
        idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    ) -> UploadIntentResponse:
        safe_key = _validate_idempotency_key(idempotency_key)
        dataset_id = uuid5(NAMESPACE_URL, f"resolvelab:{workspace.workspace_id}:{safe_key}")
        object_key = f"raw/{workspace.workspace_id}/{dataset_id}.csv"
        requested_deadline = datetime.now(UTC) + timedelta(hours=RAW_DELETE_DEADLINE_HOURS)
        try:
            upload = resolved_dataset_repository.create_upload(
                dataset_id=dataset_id,
                workspace_id=workspace.workspace_id,
                name=request.dataset_name,
                raw_object_key=object_key,
                declared_size_bytes=request.declared_size_bytes,
                content_type=request.content_type,
                raw_delete_due_at=requested_deadline,
                actor_user_id=subject.subject,
            )
        except ValueError as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key already used",
            ) from error
        signed_request = resolved_object_store.create_upload_request(
            object_key=upload.raw_object_key,
            content_type=upload.content_type,
            lifetime=timedelta(seconds=UPLOAD_REQUEST_LIFETIME_SECONDS),
        )
        return UploadIntentResponse(
            dataset_id=upload.dataset_id,
            upload_url=signed_request.url,
            upload_headers=signed_request.headers,
            expires_at=signed_request.expires_at,
            raw_delete_due_at=upload.raw_delete_due_at,
            limits=UploadLimits(),
        )

    @app.post(
        "/api/v1/datasets/{dataset_id}/validate",
        response_model=CsvValidationResponse,
        tags=["datasets"],
        summary="Validate an uploaded CSV without logging its contents",
    )
    def validate_uploaded_dataset(
        dataset_id: UUID,
        request: CsvValidationRequest,
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> CsvValidationResponse:
        upload = resolved_dataset_repository.get_upload(workspace.workspace_id, dataset_id)
        if upload is None:
            raise _resource_not_found()
        try:
            metadata = resolved_object_store.stat(upload.raw_object_key)
            if (
                metadata.size_bytes > upload.declared_size_bytes
                or metadata.size_bytes > MAXIMUM_UPLOAD_BYTES
            ):
                _discard_rejected_upload(
                    object_store=resolved_object_store,
                    dataset_repository=resolved_dataset_repository,
                    workspace_id=workspace.workspace_id,
                    dataset_id=dataset_id,
                    object_key=upload.raw_object_key,
                    reason="upload_size_mismatch",
                )
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Uploaded object exceeds its declared size",
                )
            observed_type = (metadata.content_type or "").split(";", maxsplit=1)[0].strip().lower()
            if observed_type != upload.content_type:
                _discard_rejected_upload(
                    object_store=resolved_object_store,
                    dataset_repository=resolved_dataset_repository,
                    workspace_id=workspace.workspace_id,
                    dataset_id=dataset_id,
                    object_key=upload.raw_object_key,
                    reason="upload_content_type_mismatch",
                )
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Uploaded object content type does not match the signed request",
                )
            payload = resolved_object_store.read(
                upload.raw_object_key, maximum_size_bytes=MAXIMUM_UPLOAD_BYTES
            )
        except ObjectNotFound as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The signed upload has not completed",
            ) from error
        except ValueError as error:
            _discard_rejected_upload(
                object_store=resolved_object_store,
                dataset_repository=resolved_dataset_repository,
                workspace_id=workspace.workspace_id,
                dataset_id=dataset_id,
                object_key=upload.raw_object_key,
                reason="upload_size_mismatch",
            )
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Uploaded object exceeds the configured limit",
            ) from error

        result = validate_csv(
            dataset_id=dataset_id,
            payload=payload,
            requested_mapping=request.column_mapping,
        )
        saved = resolved_dataset_repository.save_validation(
            workspace_id=workspace.workspace_id,
            dataset_id=dataset_id,
            observed_size_bytes=result.response.observed_size_bytes,
            content_hash=result.response.content_hash,
            row_count=result.response.row_count,
            column_count=result.response.column_count,
            mapping=result.response.applied_mapping,
            report=result.report_json,
            validation_status=result.response.status,
        )
        if not saved:
            raise _resource_not_found()
        return result.response

    @app.post(
        "/api/v1/datasets/{dataset_id}/privacy/scan",
        response_model=PrivacyScanResponse,
        tags=["datasets"],
        summary="Redact validated CSV rows and return a bounded safe preview",
    )
    def scan_dataset_privacy(
        dataset_id: UUID,
        _: PrivacyScanRequest,
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> PrivacyScanResponse:
        upload = resolved_dataset_repository.get_upload(workspace.workspace_id, dataset_id)
        if upload is None:
            raise _resource_not_found()
        if upload.validation_status != "valid" or upload.content_hash is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Dataset must pass structural validation before privacy scanning",
            )
        try:
            raw_payload = resolved_object_store.read(
                upload.raw_object_key, maximum_size_bytes=MAXIMUM_UPLOAD_BYTES
            )
        except ObjectNotFound as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The validated raw object is no longer available",
            ) from error
        try:
            redacted = redact_csv(
                payload=raw_payload,
                mapping=upload.mapping,
                service=resolved_privacy_service,
            )
        except Exception:
            resolved_dataset_repository.mark_privacy_failed(
                workspace_id=workspace.workspace_id,
                dataset_id=dataset_id,
                failure_code="redaction_failed",
            )
            try:
                resolved_object_store.delete(upload.raw_object_key)
            except Exception:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Privacy processing failed; raw deletion remains queued for retry",
                ) from None
            resolved_dataset_repository.mark_raw_deleted(
                workspace_id=workspace.workspace_id,
                dataset_id=dataset_id,
                reason="redaction_failed",
                actor_user_id="system:privacy-activity",
            )
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Privacy processing could not complete; the raw object was deleted",
            ) from None
        report: dict[str, object] = {
            "dataset_hash": upload.content_hash,
            "detector_version": redacted.detector_version,
            "entity_counts": redacted.entity_counts,
            "examples": [
                {"row_number": example.row_number, "text": example.text}
                for example in redacted.examples
            ],
        }
        saved = resolved_dataset_repository.save_privacy_scan(
            workspace_id=workspace.workspace_id,
            dataset_id=dataset_id,
            mapping=upload.mapping,
            rows=redacted.rows,
            detector_version=redacted.detector_version,
            report=report,
        )
        if not saved:
            raise _resource_not_found()
        try:
            resolved_object_store.delete(upload.raw_object_key)
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Redaction completed; raw deletion remains queued for retry",
            ) from None
        deleted_at = resolved_dataset_repository.mark_raw_deleted(
            workspace_id=workspace.workspace_id,
            dataset_id=dataset_id,
            reason="redaction_complete",
            actor_user_id="system:privacy-activity",
        )
        if deleted_at is None:
            raise _resource_not_found()
        return PrivacyScanResponse(
            dataset_id=dataset_id,
            dataset_hash=upload.content_hash,
            detector_version=redacted.detector_version,
            entity_counts=redacted.entity_counts,
            examples=[
                PrivacyPreviewExample(row_number=example.row_number, text=example.text)
                for example in redacted.examples
            ],
        )

    @app.post(
        "/api/v1/datasets/{dataset_id}/privacy/approve",
        response_model=PrivacyApprovalResponse,
        tags=["datasets"],
        summary="Record explicit privacy approval for the current dataset evidence",
    )
    def approve_dataset_privacy(
        dataset_id: UUID,
        _: PrivacyApprovalRequest,
        subject: Annotated[AuthenticatedSubject, Depends(authenticated_subject)],
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> PrivacyApprovalResponse:
        approval = resolved_dataset_repository.approve_privacy(
            workspace_id=workspace.workspace_id,
            dataset_id=dataset_id,
            approver_user_id=subject.subject,
        )
        if approval is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Privacy evidence is missing, stale, or already resolved",
            )
        return PrivacyApprovalResponse(
            dataset_id=approval.dataset_id,
            approved_at=approval.approved_at,
            approver_user_id=approval.approver_user_id,
            dataset_hash=approval.dataset_hash,
            mapping_hash=approval.mapping_hash,
            redaction_version=approval.redaction_version,
        )

    def ai_consent_state(workspace_id: UUID, dataset_id: UUID) -> AiConsentResponse:
        approved_at, granted_at = resolved_ai_consent_repository.state(workspace_id, dataset_id)
        return AiConsentResponse(
            dataset_id=dataset_id,
            available=claude_enabled,
            granted=granted_at is not None,
            granted_at=granted_at,
            approved_at=approved_at,
        )

    @app.get(
        "/api/v1/ai-consents",
        response_model=tuple[ConsentedDataset, ...],
        tags=["datasets"],
        summary="List the datasets whose owner agreed to send text to Anthropic",
    )
    def list_ai_consents(
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> tuple[ConsentedDataset, ...]:
        return resolved_ai_consent_repository.consented(workspace.workspace_id)

    @app.get(
        "/api/v1/datasets/{dataset_id}/ai-consent",
        response_model=AiConsentResponse,
        tags=["datasets"],
        summary="Show what would be sent to Anthropic and whether the owner agreed",
    )
    def get_ai_consent(
        dataset_id: UUID,
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> AiConsentResponse:
        if resolved_dataset_repository.get_upload(workspace.workspace_id, dataset_id) is None:
            raise _resource_not_found()
        return ai_consent_state(workspace.workspace_id, dataset_id)

    @app.post(
        "/api/v1/datasets/{dataset_id}/ai-consent",
        response_model=AiConsentResponse,
        tags=["datasets"],
        summary="Agree to send this dataset's redacted text to Anthropic",
    )
    def grant_ai_consent(
        dataset_id: UUID,
        request: AiConsentRequest,
        subject: Annotated[AuthenticatedSubject, Depends(authenticated_subject)],
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> AiConsentResponse:
        if resolved_dataset_repository.get_upload(workspace.workspace_id, dataset_id) is None:
            raise _resource_not_found()
        if not claude_enabled:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="AI drafting is switched off here, so there is nothing to agree to",
            )
        if request.wording_version != CONSENT_VERSION:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The wording has changed. Reload the page and read it again",
            )
        granted = resolved_ai_consent_repository.grant(
            workspace_id=workspace.workspace_id,
            dataset_id=dataset_id,
            actor_user_id=subject.subject,
            approved_at=request.approved_at,
        )
        if not granted:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Approve the redacted preview first, then reload this page",
            )
        return ai_consent_state(workspace.workspace_id, dataset_id)

    @app.delete(
        "/api/v1/datasets/{dataset_id}/ai-consent",
        response_model=AiConsentResponse,
        tags=["datasets"],
        summary="Withdraw the agreement, which stops later calls to Anthropic",
    )
    def withdraw_ai_consent(
        dataset_id: UUID,
        subject: Annotated[AuthenticatedSubject, Depends(authenticated_subject)],
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> AiConsentResponse:
        if resolved_dataset_repository.get_upload(workspace.workspace_id, dataset_id) is None:
            raise _resource_not_found()
        resolved_ai_consent_repository.withdraw(
            workspace_id=workspace.workspace_id,
            dataset_id=dataset_id,
            actor_user_id=subject.subject,
        )
        return ai_consent_state(workspace.workspace_id, dataset_id)

    @app.delete(
        "/api/v1/datasets/{dataset_id}",
        response_model=DatasetDeletionResponse,
        tags=["datasets"],
        summary="Delete a dataset and its primary private data",
    )
    def delete_dataset(
        dataset_id: UUID,
        subject: Annotated[AuthenticatedSubject, Depends(authenticated_subject)],
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> DatasetDeletionResponse:
        upload = resolved_dataset_repository.get_upload(workspace.workspace_id, dataset_id)
        if upload is None:
            raise _resource_not_found()
        try:
            resolved_object_store.delete(upload.raw_object_key)
        except Exception:
            # Once the raw file is gone there is nothing in storage to wait for.
            if upload.raw_deleted_at is None:
                resolved_dataset_repository.request_deletion(
                    workspace_id=workspace.workspace_id, dataset_id=dataset_id
                )
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Dataset deletion is queued for retry",
                ) from None
        deleted = resolved_dataset_repository.delete_dataset(
            workspace_id=workspace.workspace_id,
            dataset_id=dataset_id,
            actor_user_id=subject.subject,
        )
        if deleted is None:
            raise _resource_not_found()
        return DatasetDeletionResponse(
            dataset_id=deleted.dataset_id,
            completed_at=deleted.completed_at,
            raw_object_deleted=deleted.raw_object_deleted,
        )

    @app.post(
        "/api/v1/datasets/{dataset_id}/categories/discover",
        response_model=CategoryAnalysisResponse,
        tags=["analysis"],
        summary="Discover stable categories from approved redacted tickets",
    )
    def discover_categories(
        dataset_id: UUID,
        request: CategoryAnalysisRequest,
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> CategoryAnalysisResponse:
        upload = resolved_dataset_repository.get_upload(workspace.workspace_id, dataset_id)
        if (
            upload is None
            or upload.privacy_status != "approved"
            or upload.raw_deleted_at is None
            or upload.content_hash is None
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Approved redacted data is required before category discovery",
            )
        analysis_id = category_analysis_id(
            dataset_id=dataset_id,
            dataset_hash=upload.content_hash,
            split_seed=request.split_seed,
            embedding_version=EMBEDDING_VERSION,
        )
        existing = resolved_category_repository.get_analysis(
            workspace_id=workspace.workspace_id,
            analysis_id=analysis_id,
        )
        if existing is not None:
            return existing
        tickets = resolved_category_repository.load_tickets(
            workspace_id=workspace.workspace_id,
            dataset_id=dataset_id,
        )
        cached_embeddings = resolved_category_repository.load_embeddings(
            workspace_id=workspace.workspace_id,
            dataset_id=dataset_id,
            provider_version=EMBEDDING_VERSION,
        )
        try:
            analysis = resolved_category_pipeline.analyse(
                tickets=tickets,
                dataset_id=dataset_id,
                dataset_hash=upload.content_hash,
                split_seed=request.split_seed,
                cached_embeddings=cached_embeddings,
            )
        except ValueError as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Category discovery could not produce a stable analysis",
            ) from error
        response = analysis_response(dataset_id, analysis)
        try:
            resolved_category_repository.save_analysis(
                workspace_id=workspace.workspace_id,
                dataset_id=dataset_id,
                analysis=analysis,
                response=response,
            )
        except DatasetDeleted:
            raise _resource_not_found() from None
        return response

    @app.post(
        "/api/v1/datasets/{dataset_id}/opportunities/score",
        response_model=OpportunityScoringResponse,
        tags=["analysis"],
        summary="Score category automation opportunities from train-only evidence",
    )
    def score_dataset_opportunities(
        dataset_id: UUID,
        request: OpportunityScoringRequest,
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> OpportunityScoringResponse:
        upload = resolved_dataset_repository.get_upload(workspace.workspace_id, dataset_id)
        if upload is None:
            raise _resource_not_found()
        if (
            upload.privacy_status != "approved"
            or upload.raw_deleted_at is None
            or upload.content_hash is None
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Approved redacted data is required before opportunity scoring",
            )
        categories, tickets = resolved_opportunity_repository.load_inputs(
            workspace_id=workspace.workspace_id,
            dataset_id=dataset_id,
            analysis_id=request.analysis_id,
        )
        try:
            scoring = calculate_opportunities(
                analysis_id=request.analysis_id,
                categories=categories,
                tickets=tickets,
            )
        except ValueError as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A completed category analysis is required before opportunity scoring",
            ) from error
        existing = resolved_opportunity_repository.get_scoring(
            workspace_id=workspace.workspace_id,
            scoring_id=scoring.scoring_id,
        )
        if existing is not None:
            return existing
        response = scoring_response(dataset_id, scoring)
        resolved_opportunity_repository.save_scoring(
            workspace_id=workspace.workspace_id,
            dataset_id=dataset_id,
            scoring=scoring,
            response=response,
        )
        return response

    @app.post(
        "/api/v1/datasets/{dataset_id}/workflow-candidates/generate",
        response_model=WorkflowCandidateResponse,
        tags=["analysis"],
        summary="Generate typed workflow candidates from scored opportunities",
    )
    def generate_dataset_workflow_candidates(
        dataset_id: UUID,
        request: WorkflowCandidateRequest,
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> WorkflowCandidateResponse:
        upload = resolved_dataset_repository.get_upload(workspace.workspace_id, dataset_id)
        if upload is None:
            raise _resource_not_found()
        if (
            upload.privacy_status != "approved"
            or upload.raw_deleted_at is None
            or upload.content_hash is None
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Approved redacted data is required before candidate generation",
            )
        scoring = resolved_workflow_candidate_repository.get_scoring(
            workspace_id=workspace.workspace_id,
            dataset_id=dataset_id,
            scoring_id=request.scoring_id,
        )
        if scoring is None:
            raise _resource_not_found()
        existing = resolved_workflow_candidate_repository.get_generation(
            workspace_id=workspace.workspace_id,
            generation_id=candidate_generation_id(scoring.scoring_id),
        )
        if existing is not None:
            return existing
        try:
            generated = generate_candidates(
                scoring=scoring,
                provider=resolved_workflow_proposal_provider,
            )
        except InvalidWorkflowCandidate as error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Workflow proposal failed schema validation",
            ) from error
        resolved_workflow_candidate_repository.save_generation(
            workspace_id=workspace.workspace_id,
            response=generated,
        )
        return generated

    @app.post(
        "/api/v1/datasets/{dataset_id}/evidence/retrieve",
        response_model=EvidencePackResponse,
        tags=["evaluation"],
        summary="Retrieve allowed train evidence for one held-out ticket",
    )
    def retrieve_dataset_evidence(
        dataset_id: UUID,
        request: EvidenceRetrievalRequest,
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> EvidencePackResponse:
        upload = resolved_dataset_repository.get_upload(workspace.workspace_id, dataset_id)
        if upload is None:
            raise _resource_not_found()
        if (
            upload.privacy_status != "approved"
            or upload.raw_deleted_at is None
            or upload.content_hash is None
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Approved redacted data is required before evidence retrieval",
            )
        query, sources = resolved_evidence_repository.load_retrieval_inputs(
            workspace_id=workspace.workspace_id,
            dataset_id=dataset_id,
            category_id=request.category_id,
            ticket_id=request.ticket_id,
        )
        if query is None:
            raise _resource_not_found()
        try:
            response, selected_sources = retrieve_evidence(
                dataset_id=dataset_id,
                category_id=request.category_id,
                query=query,
                sources=sources,
                limit=request.limit,
            )
        except ValueError as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="No allowed train evidence is available for this category",
            ) from error
        existing = resolved_evidence_repository.get_pack(
            workspace_id=workspace.workspace_id,
            evidence_pack_id=response.evidence_pack_id,
        )
        if existing is not None:
            return existing
        resolved_evidence_repository.save_pack(
            workspace_id=workspace.workspace_id,
            sources=selected_sources,
            response=response,
        )
        return response

    @app.post(
        "/api/v1/datasets/{dataset_id}/evidence/verify-citations",
        response_model=CitationVerificationResponse,
        tags=["evaluation"],
        summary="Verify draft claim citations against active in-scope evidence",
    )
    def verify_dataset_citations(
        dataset_id: UUID,
        request: CitationVerificationRequest,
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> CitationVerificationResponse:
        upload = resolved_dataset_repository.get_upload(workspace.workspace_id, dataset_id)
        if upload is None:
            raise _resource_not_found()
        active_evidence = resolved_evidence_repository.load_active_evidence(
            workspace_id=workspace.workspace_id,
            dataset_id=dataset_id,
            evidence_pack_id=request.evidence_pack_id,
        )
        if active_evidence is None:
            raise _resource_not_found()
        return verify_citations(
            evidence_pack_id=request.evidence_pack_id,
            claims=request.claims,
            active_evidence=active_evidence,
        )

    @app.post(
        "/api/v1/datasets/{dataset_id}/draft-decisions/generate",
        response_model=DraftDecisionResponse,
        tags=["evaluation"],
        summary="Generate one held-out draft decision with deterministic safety gates",
    )
    def generate_dataset_draft_decision(
        dataset_id: UUID,
        request: DraftDecisionRequest,
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> DraftDecisionResponse:
        upload = resolved_dataset_repository.get_upload(workspace.workspace_id, dataset_id)
        if upload is None:
            raise _resource_not_found()
        if (
            upload.privacy_status != "approved"
            or upload.raw_deleted_at is None
            or upload.content_hash is None
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Approved redacted data is required before draft evaluation",
            )
        context = resolved_draft_decision_repository.load_policy_context(
            workspace_id=workspace.workspace_id,
            dataset_id=dataset_id,
            category_id=request.category_id,
        )
        if context is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A generated workflow candidate is required before draft evaluation",
            )
        ticket_id = request.ticket_id or resolved_evidence_repository.select_held_out_ticket(
            workspace_id=workspace.workspace_id,
            dataset_id=dataset_id,
            category_id=request.category_id,
        )
        if ticket_id is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="No held-out ticket is available for this category",
            )
        query, sources = resolved_evidence_repository.load_retrieval_inputs(
            workspace_id=workspace.workspace_id,
            dataset_id=dataset_id,
            category_id=request.category_id,
            ticket_id=ticket_id,
        )
        if query is None:
            raise _resource_not_found()
        if not sources:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="No allowed train evidence is available for this category",
            )
        response = run_draft_workflow(
            DraftRun(
                workspace_id=workspace.workspace_id,
                dataset_id=dataset_id,
                category_id=request.category_id,
                policy=context,
                query=query,
                sources=sources,
                evidence_repository=resolved_evidence_repository,
                generator=resolved_draft_generator,
            )
        )
        resolved_draft_decision_repository.save_decision(
            workspace_id=workspace.workspace_id,
            response=response,
        )
        return response

    @app.post(
        "/api/v1/datasets/{dataset_id}/held-out-evaluations",
        response_model=HeldOutEvaluationResponse,
        tags=["evaluation"],
        summary="Evaluate a workflow candidate against the test split",
    )
    def create_held_out_evaluation(
        dataset_id: UUID,
        request: HeldOutEvaluationRequest,
        workspace: Annotated[WorkspaceResponse, Depends(current_workspace)],
    ) -> HeldOutEvaluationResponse:
        upload = resolved_dataset_repository.get_upload(workspace.workspace_id, dataset_id)
        if upload is None:
            raise _resource_not_found()
        if (
            upload.privacy_status != "approved"
            or upload.raw_deleted_at is None
            or upload.content_hash is None
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Approved redacted data is required before held-out evaluation",
            )
        inputs = resolved_held_out_evaluation_repository.load_inputs(
            workspace_id=workspace.workspace_id,
            dataset_id=dataset_id,
            generation_id=request.generation_id,
        )
        if inputs is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A generated workflow candidate is required before held-out evaluation",
            )
        context, cases = inputs
        try:
            response = evaluate_held_out(
                context=context,
                cases=cases,
                request=request,
                judge=resolved_reply_judge,
            )
        except ValueError as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(error),
            ) from error
        existing = resolved_held_out_evaluation_repository.get_evaluation(
            workspace_id=workspace.workspace_id,
            evaluation_id=response.evaluation_id,
        )
        if existing is not None:
            return existing
        resolved_held_out_evaluation_repository.save_evaluation(
            workspace_id=workspace.workspace_id,
            response=response,
        )
        return response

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


def _client_identity(request: Request, *, trust_proxy_headers: bool) -> str:
    observed = "unknown-client" if request.client is None else request.client.host
    if not trust_proxy_headers:
        return observed
    forwarded = request.headers.get("x-forwarded-for", "")
    if not forwarded or len(forwarded) > 256:
        return observed
    candidate = forwarded.split(",", maxsplit=1)[0].strip()
    try:
        return str(ip_address(candidate))
    except ValueError:
        return observed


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


def _validate_idempotency_key(value: str) -> str:
    key = value.strip()
    if not 16 <= len(key) <= 128 or not all(
        character.isalnum() or character in "-_." for character in key
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid Idempotency-Key",
        )
    return key


def _discard_rejected_upload(
    *,
    object_store: ObjectStore,
    dataset_repository: DatasetRepository,
    workspace_id: UUID,
    dataset_id: UUID,
    object_key: str,
    reason: str,
) -> None:
    try:
        object_store.delete(object_key)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Uploaded object was rejected; raw deletion remains queued for retry",
        ) from None
    deleted_at = dataset_repository.mark_raw_deleted(
        workspace_id=workspace_id,
        dataset_id=dataset_id,
        reason=reason,
        actor_user_id="system:upload-validation",
    )
    if deleted_at is None:
        raise _resource_not_found()


app = create_app()
