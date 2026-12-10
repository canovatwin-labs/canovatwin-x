"""Versioned HTTP routes over the existing analysis and history services."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime
from hmac import compare_digest
from pathlib import PurePosixPath
from typing import Annotated

from fastapi import Depends, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import ValidationError
from starlette.exceptions import HTTPException

from ..assets import AssetDefinition, AssetDetail, AssetSummary
from ..comparison import ComparisonConflict, RunComparison, compare_runs
from ..contracts import AnalysisRequest, ResearchInputs
from ..coverage import ChannelCoverage, channel_coverage
from ..dataset_intake.models import IntakeError
from ..dataset_intake.upload import intake_limits, read_upload
from ..history import HistoryService
from ..knowledge import demo_documents
from ..operating import GenerationMetadata, OperatingConditions, generate_operating_case
from ..persistence.errors import (
    Conflict,
    InvalidTransition,
    NotFound,
    ReplayIncompatible,
    StorageBusy,
    StorageError,
)
from ..persistence.models import (
    AuditEvent,
    FeedbackSummary,
    IncidentStatus,
    IncidentSummary,
    RecordedAnalysis,
    ReplayOutcome,
    RunSummary,
    Transition,
)
from ..persistence.sqlite import MAX_OFFSET, SQLiteRepository
from ..policy import Policy, default_policy
from ..registry import ACTIVE_IDS, REGISTRY, AgentDefinition
from ..snapshots import capture_history
from ..stream_experiment import StreamRecipe, run_stream_experiment
from ..telemetry import Scenario, generate_case, start_observed_at
from ..version import ENGINE_VERSION
from .boundary import APIProblem, RequestBoundaryMiddleware, decode_body, error_response, safe_issues
from .models import (
    APPLICATION_VERSION,
    AnalyzeBody,
    CSVBody,
    ErrorEnvelope,
    Health,
    Page,
    Principal,
    Readiness,
    ReplayBody,
    ResourceId,
    ScenarioBody,
    StatusBody,
    StreamBody,
)
from .panel import register_panel
from .settings import APISettings

Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=MAX_OFFSET)]


def create_app(settings: APISettings) -> FastAPI:
    settings = APISettings.model_validate(settings.model_dump())

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        with SQLiteRepository(settings.database, create=True):
            pass
        yield

    # Own the public wording: Python 3.12 and 3.13+ use different HTTP reason
    # phrases for 413/422, which otherwise changes the generated panel contract.
    error_descriptions = {
        400: "Bad Request",
        401: "Unauthorized",
        403: "Forbidden",
        404: "Not Found",
        405: "Method Not Allowed",
        409: "Conflict",
        413: "Content Too Large",
        415: "Unsupported Media Type",
        422: "Unprocessable Content",
        500: "Internal Server Error",
        503: "Service Unavailable",
    }
    error_models = {
        code: {"model": ErrorEnvelope, "description": description}
        for code, description in error_descriptions.items()
    }
    app = FastAPI(
        title="CanovaTwin X",
        version=APPLICATION_VERSION,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        responses=error_models,
    )
    app.state.settings = settings
    register_panel(app)
    if settings.allowed_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(settings.allowed_origins),
            allow_credentials=False,
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type"],
            expose_headers=["X-Request-ID"],
        )
    app.add_middleware(RequestBoundaryMiddleware, limit=settings.max_request_bytes)
    bearer = HTTPBearer(scheme_name="LocalBearer", auto_error=False)

    def principal(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> Principal:
        token = credentials.credentials if credentials else ""
        if token and token.isascii() and len(token) <= 256:
            if compare_digest(token, settings.write_token.get_secret_value()):
                return Principal(role="writer", actor="api-writer")
            if compare_digest(token, settings.read_token.get_secret_value()):
                return Principal(role="reader", actor="api-reader")
        raise APIProblem(
            401,
            "AUTHENTICATION_REQUIRED",
            "A valid bearer token is required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    def reader(user: Annotated[Principal, Depends(principal)]) -> Principal:
        return user

    def writer(user: Annotated[Principal, Depends(principal)]) -> Principal:
        if user.role != "writer":
            raise APIProblem(403, "WRITE_PERMISSION_REQUIRED", "This operation requires writer access")
        return user

    async def analysis_body(request: Request, user: Annotated[Principal, Depends(writer)]) -> AnalyzeBody:
        return await decode_body(request, AnalyzeBody)

    async def scenario_body(request: Request, user: Annotated[Principal, Depends(writer)]) -> ScenarioBody:
        return await decode_body(request, ScenarioBody)

    async def status_body(request: Request, user: Annotated[Principal, Depends(writer)]) -> StatusBody:
        return await decode_body(request, StatusBody)

    async def csv_body(request: Request, user: Annotated[Principal, Depends(writer)]) -> CSVBody:
        return await decode_body(request, CSVBody)

    async def stream_body(request: Request, user: Annotated[Principal, Depends(writer)]) -> StreamBody:
        return await decode_body(request, StreamBody)

    async def replay_body(request: Request, user: Annotated[Principal, Depends(writer)]) -> ReplayBody:
        return await decode_body(request, ReplayBody, optional=True)

    @app.exception_handler(APIProblem)
    async def api_problem(request: Request, error: APIProblem):
        return error_response(
            request, error.status, error.code, error.message, issues=error.issues, headers=error.headers
        )

    @app.exception_handler(RequestValidationError)
    async def invalid_parameters(request: Request, error: RequestValidationError):
        return error_response(
            request,
            422,
            "INVALID_REQUEST",
            "Request parameters do not match the contract",
            issues=safe_issues(error.errors()),
        )

    @app.exception_handler(StorageError)
    async def storage_failure(request: Request, error: StorageError):
        status = (
            404
            if isinstance(error, NotFound)
            else 409
            if isinstance(error, (Conflict, InvalidTransition, ReplayIncompatible))
            else 503
        )
        headers = {"Retry-After": "1"} if isinstance(error, StorageBusy) else None
        return error_response(
            request, status, error.code, "History operation could not be completed", headers=headers
        )

    @app.exception_handler(HTTPException)
    async def http_failure(request: Request, error: HTTPException):
        return error_response(
            request,
            error.status_code,
            f"HTTP_{error.status_code}",
            "HTTP request could not be completed",
            headers=error.headers,
        )

    @app.exception_handler(Exception)
    async def unexpected_failure(request: Request, error: Exception):
        return error_response(request, 500, "INTERNAL_ERROR", "The operation failed unexpectedly")

    @app.get("/health", response_model=Health)
    def health():
        return Health()

    @app.get("/api/v1/health", response_model=Readiness)
    def readiness(user: Annotated[Principal, Depends(reader)]):
        with SQLiteRepository(settings.database, read_only=True) as repo:
            repo.list_incidents(limit=1)
        return Readiness(
            engine_version=ENGINE_VERSION, registered_agents=len(REGISTRY), active_agents=len(ACTIVE_IDS)
        )

    @app.get("/api/v1/session", response_model=Principal)
    def session(user: Annotated[Principal, Depends(reader)]):
        return user

    @app.get("/api/v1/agents", response_model=tuple[AgentDefinition, ...])
    def agents(user: Annotated[Principal, Depends(reader)]):
        return REGISTRY

    def configured_asset(asset_id: str) -> AssetDefinition:
        for asset in settings.assets:
            if asset.asset_id == asset_id:
                return asset
        raise APIProblem(422, "INVALID_REQUEST", "Synthetic experiments require a configured asset")

    def synthetic_asset(asset_id: str) -> AssetDefinition:
        """Scenarios and streams run on the twin only; a site asset keeps only site data."""
        asset = configured_asset(asset_id)
        if asset.source != "synthetic":
            raise APIProblem(422, "INVALID_REQUEST", "Synthetic experiments require a synthetic asset")
        return asset

    def analysis_policy(request: AnalysisRequest, override: Policy | None = None) -> Policy | None:
        """Engine defaults, then the asset's configured constants, then an explicit override.

        None when nothing differs from the defaults, so unconfigured assets keep exactly
        the policy (and incident identity) they had before per-asset settings existed.
        """
        asset = next((a for a in settings.assets if a.asset_id == request.window.asset_id), None)
        changes = asset.analysis.policy_overrides() if asset else {}
        if override is not None:
            # A small override must not silently replace mvp12's budgets with
            # the standalone Policy model's core6 defaults.
            changes |= override.model_dump(exclude_unset=True)
        if not changes:
            return None
        return Policy.model_validate(default_policy(request).model_dump() | changes)

    def summarize_asset(rollup):
        definition = next((asset for asset in settings.assets if asset.asset_id == rollup.asset_id), None)
        return AssetSummary(**rollup.model_dump(), definition=definition)

    def operating_conditions(asset: AssetDefinition, override: OperatingConditions | None):
        return OperatingConditions.model_validate(
            asset.default_conditions.model_dump()
            | (override.model_dump(exclude_unset=True) if override else {})
        )

    @app.get("/api/v1/assets", response_model=Page[AssetSummary])
    def assets(
        user: Annotated[Principal, Depends(reader)],
        limit: Limit = 20,
        offset: Offset = 0,
        configured_only: bool = False,
    ):
        with SQLiteRepository(settings.database, read_only=True) as repo:
            items = repo.asset_inventory(
                tuple(asset.asset_id for asset in settings.assets),
                limit=limit,
                offset=offset,
                configured_only=configured_only,
            )
        return Page[AssetSummary](
            items=tuple(summarize_asset(item) for item in items), limit=limit, offset=offset
        )

    @app.get("/api/v1/assets/detail", response_model=AssetDetail)
    def asset_detail(
        asset_id: Annotated[str, Query(min_length=1, max_length=100)],
        user: Annotated[Principal, Depends(reader)],
    ):
        with SQLiteRepository(settings.database, read_only=True) as repo:
            items = repo.asset_inventory(
                tuple(asset.asset_id for asset in settings.assets), asset_id=asset_id, limit=1
            )
        if not items:
            raise NotFound("Asset was not found in configuration or recorded history")
        return AssetDetail(asset=summarize_asset(items[0]))

    @app.get("/api/v1/assets/runs", response_model=Page[RunSummary])
    def asset_runs(
        asset_id: Annotated[str, Query(min_length=1, max_length=100)],
        user: Annotated[Principal, Depends(reader)],
        limit: Limit = 20,
        offset: Offset = 0,
    ):
        with SQLiteRepository(settings.database, read_only=True) as repo:
            if not repo.asset_inventory(
                tuple(asset.asset_id for asset in settings.assets), asset_id=asset_id, limit=1
            ):
                raise NotFound("Asset was not found")
            items = repo.list_asset_runs(asset_id, limit=limit, offset=offset)
        return Page[RunSummary](items=items, limit=limit, offset=offset)

    @app.get("/api/v1/incidents", response_model=Page[IncidentSummary])
    def incidents(
        user: Annotated[Principal, Depends(reader)],
        status: IncidentStatus | None = None,
        limit: Limit = 20,
        offset: Offset = 0,
        asset_id: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
        pending: Annotated[
            bool, Query(description="Only open and investigating incidents: the review queue.")
        ] = False,
    ):
        with SQLiteRepository(settings.database, read_only=True) as repo:
            items = repo.list_incidents(
                status=status, limit=limit, offset=offset, asset_id=asset_id, pending=pending
            )
        return Page[IncidentSummary](items=items, limit=limit, offset=offset)

    @app.get("/api/v1/incidents/{incident_id}", response_model=IncidentSummary)
    def incident(incident_id: ResourceId, user: Annotated[Principal, Depends(reader)]):
        with SQLiteRepository(settings.database, read_only=True) as repo:
            return repo.get_incident(incident_id)

    @app.get("/api/v1/incidents/{incident_id}/runs", response_model=Page[RunSummary])
    def incident_runs(
        incident_id: ResourceId,
        user: Annotated[Principal, Depends(reader)],
        limit: Limit = 20,
        offset: Offset = 0,
    ):
        with SQLiteRepository(settings.database, read_only=True) as repo:
            items = repo.list_runs(incident_id, limit=limit, offset=offset)
        return Page[RunSummary](items=items, limit=limit, offset=offset)

    @app.get("/api/v1/incidents/{incident_id}/audit", response_model=Page[AuditEvent])
    def audit(
        incident_id: ResourceId,
        user: Annotated[Principal, Depends(reader)],
        limit: Limit = 20,
        offset: Offset = 0,
    ):
        with SQLiteRepository(settings.database, read_only=True) as repo:
            items = repo.audit(incident_id, limit=limit, offset=offset)
        return Page[AuditEvent](items=items, limit=limit, offset=offset)

    @app.get("/api/v1/runs/{run_id}", response_model=RecordedAnalysis)
    def analysis_run(run_id: ResourceId, user: Annotated[Principal, Depends(reader)]):
        with SQLiteRepository(settings.database, read_only=True) as repo:
            return repo.get_run(run_id)

    @app.get("/api/v1/runs/{run_id}/coverage", response_model=ChannelCoverage)
    def run_coverage(run_id: ResourceId, user: Annotated[Principal, Depends(reader)]):
        """Fault classes the run's measured channels can and cannot diagnose."""
        with SQLiteRepository(settings.database, read_only=True) as repo:
            return channel_coverage(repo.get_run(run_id).request.window)

    @app.get("/api/v1/comparisons", response_model=RunComparison)
    def comparison(
        baseline: ResourceId,
        candidate: ResourceId,
        user: Annotated[Principal, Depends(reader)],
    ):
        with SQLiteRepository(settings.database, read_only=True) as repo:
            before, after = repo.get_run(baseline), repo.get_run(candidate)
        try:
            return compare_runs(before, after)
        except ComparisonConflict as error:
            raise APIProblem(409, "COMPARISON_INCOMPATIBLE", str(error)) from None

    @app.post(
        "/api/v1/analyses",
        response_model=RecordedAnalysis,
        status_code=201,
        openapi_extra=_body_schema("AnalyzeBody"),
    )
    def analyze(
        body: Annotated[AnalyzeBody, Depends(analysis_body)], user: Annotated[Principal, Depends(writer)]
    ):
        window = body.request.window
        if window.source == "synthetic" and any(
            asset.asset_id == window.asset_id and asset.source == "site" for asset in settings.assets
        ):
            raise APIProblem(422, "INVALID_REQUEST", "A site asset accepts only declared external data")
        policy = analysis_policy(body.request, body.policy)
        with SQLiteRepository(settings.database) as repo:
            return HistoryService(repo).analyze(body.request, policy=policy, actor=user.actor)

    @app.post(
        "/api/v1/analyses/scenario",
        response_model=RecordedAnalysis,
        status_code=201,
        openapi_extra=_body_schema("ScenarioBody"),
    )
    def analyze_scenario(
        body: Annotated[ScenarioBody, Depends(scenario_body)], user: Annotated[Principal, Depends(writer)]
    ):
        asset = synthetic_asset(body.asset_id)
        if body.profile == "core6" and body.documents is not None:
            raise APIProblem(422, "INVALID_REQUEST", "Documents require the mvp12 profile")
        generation = None
        if body.conditions is not None:
            conditions = operating_conditions(asset, body.conditions)

            def operating(start: datetime) -> GenerationMetadata:
                return GenerationMetadata(
                    scenario=Scenario(body.scenario),
                    count=body.count,
                    seed=body.seed,
                    start=start,
                    conditions=conditions,
                    asset_id=body.asset_id,
                )

            generation = operating(
                body.start
                or start_observed_at(
                    datetime.now(UTC),
                    lambda probe: generate_operating_case(operating(probe)).observation_time,
                )
            )
            case = generate_operating_case(generation)
        else:
            case = generate_case(
                Scenario(body.scenario),
                count=body.count,
                seed=body.seed,
                start=body.start,
                asset_id=body.asset_id,
            )
        research = (
            ResearchInputs(documents=body.documents if body.documents is not None else demo_documents())
            if body.profile == "mvp12"
            else None
        )
        request = AnalysisRequest(window=case.window, as_of=case.observation_time, research=research)
        with SQLiteRepository(settings.database) as repo:
            if body.capture_history:
                request = capture_history(repo, request)
            return HistoryService(repo).analyze(
                request, policy=analysis_policy(request), actor=user.actor, generation=generation
            )

    @app.post(
        "/api/v1/analyses/stream",
        response_model=RecordedAnalysis,
        status_code=201,
        openapi_extra=_body_schema("StreamBody"),
    )
    def analyze_stream(
        body: Annotated[StreamBody, Depends(stream_body)], user: Annotated[Principal, Depends(writer)]
    ):
        asset = synthetic_asset(body.asset_id)
        conditions = operating_conditions(asset, body.conditions)

        def stream_recipe(start: datetime) -> StreamRecipe:
            return StreamRecipe(
                generation=GenerationMetadata(
                    scenario=body.scenario,
                    count=body.count,
                    seed=body.seed,
                    start=start,
                    conditions=conditions,
                    asset_id=body.asset_id,
                ),
                delivery=body.delivery,
            )

        try:
            recipe = stream_recipe(
                body.start
                or start_observed_at(
                    datetime.now(UTC), lambda probe: run_stream_experiment(stream_recipe(probe)).as_of
                )
            )
            experiment = run_stream_experiment(recipe)
        except ValueError:
            raise APIProblem(
                422, "INVALID_REQUEST", "Transport replay has insufficient valid samples"
            ) from None
        research = ResearchInputs(documents=demo_documents()) if body.profile == "mvp12" else None
        request = AnalysisRequest(window=experiment.window, as_of=experiment.as_of, research=research)
        with SQLiteRepository(settings.database) as repo:
            return HistoryService(repo).analyze(
                request, policy=analysis_policy(request), actor=user.actor, stream_experiment=experiment
            )

    @app.post(
        "/api/v1/analyses/csv",
        response_model=RecordedAnalysis,
        status_code=201,
        openapi_extra=_body_schema("CSVBody"),
    )
    def analyze_csv(body: Annotated[CSVBody, Depends(csv_body)], user: Annotated[Principal, Depends(writer)]):
        """Analyse an uploaded site CSV; rejections carry a Turkish message for the panel."""
        asset = next((asset for asset in settings.assets if asset.asset_id == body.asset_id), None)
        if asset is None:
            raise APIProblem(422, "CSV_REJECTED", f"Ekipman yapılandırmada tanımlı değil: {body.asset_id}.")
        if asset.source == "synthetic":
            # System audit, finding 8: site data must not join a synthetic unit's history.
            sites = ", ".join(a.asset_id for a in settings.assets if a.source == "site")
            raise APIProblem(
                422,
                "CSV_REJECTED",
                f"{body.asset_id} sentetik bir ünite; CSV yalnız saha ekipmanına yüklenebilir"
                + (f" ({sites})." if sites else "."),
            )
        try:
            window, upload = read_upload(
                body.csv.encode("utf-8"),
                timestamp_column=body.timestamp_column,
                channels=body.channels,
                asset_id=body.asset_id,
                count=body.count,
                delimiter=body.delimiter,
                decimal=body.decimal,
                timezone=body.timezone,
                # The browser's name for the file; a path from another client keeps its last part.
                file_name=PurePosixPath(body.file_name.replace("\\", "/")).name or None
                if body.file_name
                else None,
                latest=datetime.now(UTC),
            )
        except IntakeError as error:
            raise APIProblem(422, "CSV_REJECTED", error.turkish) from None
        except ValidationError:
            raise APIProblem(422, "CSV_REJECTED", "Dosya adı geçersiz.") from None
        request = AnalysisRequest(window=window, as_of=window.samples[-1].timestamp)
        base = analysis_policy(request) or default_policy(request)
        policy = Policy.model_validate(base.model_dump() | intake_limits(body.expected_interval_s, window))
        with SQLiteRepository(settings.database) as repo:
            return HistoryService(repo).analyze(request, policy=policy, actor=user.actor, upload=upload)

    @app.post(
        "/api/v1/incidents/{incident_id}/status",
        response_model=IncidentSummary,
        openapi_extra=_body_schema("StatusBody"),
    )
    def change_status(
        incident_id: ResourceId,
        body: Annotated[StatusBody, Depends(status_body)],
        user: Annotated[Principal, Depends(writer)],
    ):
        change = Transition(
            incident_id=incident_id,
            target=body.target,
            expected_revision=body.expected_revision,
            reason=body.reason,
            actor=user.actor,
            outcome=body.outcome,
        )
        with SQLiteRepository(settings.database) as repo:
            return repo.transition(change)

    @app.get("/api/v1/feedback", response_model=FeedbackSummary)
    def feedback(user: Annotated[Principal, Depends(reader)]):
        """Technician outcomes of closed incidents, counted from the audit trail."""
        with SQLiteRepository(settings.database, read_only=True) as repo:
            return repo.feedback_summary()

    @app.post(
        "/api/v1/runs/{run_id}/replay",
        response_model=ReplayOutcome,
        status_code=201,
        openapi_extra=_body_schema("ReplayBody", required=False),
    )
    def replay(
        run_id: ResourceId,
        body: Annotated[ReplayBody, Depends(replay_body)],
        user: Annotated[Principal, Depends(writer)],
    ):
        with SQLiteRepository(settings.database) as repo:
            return HistoryService(repo).replay(run_id, actor=user.actor)

    # Core contracts are deliberately strict. Raw JSON decoding preserves their JSON
    # date/tuple semantics while the same schemas remain visible to OpenAPI clients.
    original_openapi = app.openapi

    def openapi():
        schema = original_openapi()
        definitions = schema.setdefault("components", {}).setdefault("schemas", {})
        for model in (AnalyzeBody, ScenarioBody, StatusBody, ReplayBody, StreamBody, CSVBody):
            generated = model.model_json_schema(ref_template="#/components/schemas/{model}")
            definitions.update(generated.pop("$defs", {}))
            definitions[model.__name__] = generated
        return schema

    app.openapi = openapi
    return app


def _body_schema(name: str, *, required: bool = True) -> dict:
    return {
        "requestBody": {
            "required": required,
            "content": {"application/json": {"schema": {"$ref": f"#/components/schemas/{name}"}}},
        }
    }
