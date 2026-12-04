"""FastAPI application factory, lifespan repository startup, CORS, and error handlers."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.ai.cache import FileExplanationCache
from app.api.errors import (
    ApiDomainError,
    handle_domain_error,
    handle_http_exception,
    handle_unexpected_error,
    handle_validation_error,
)
from app.api.router import api_v1_router
from app.api.routes import health
from app.core.config import AppSettings
from app.repositories.dataset_repository import DatasetRepository
from app.schemas.api import ApiErrorResponse
from app.services.replay_service import ReplayService


def create_app(settings: AppSettings | None = None) -> FastAPI:
    """Construct configured FastAPI application with server-owned dataset registry."""
    resolved_settings = settings or AppSettings.from_env()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        cache = FileExplanationCache(
            synthetic_dir=resolved_settings.explanation_cache_dir,
            restricted_dir=resolved_settings.restricted_cache_dir,
        )
        repo = DatasetRepository(settings=resolved_settings, cache=cache)
        repo.load_registered_datasets()
        replay_service = ReplayService(settings=resolved_settings, repository=repo)

        application.state.settings = resolved_settings
        application.state.cache = cache
        application.state.repository = repo
        application.state.replay_service = replay_service
        yield

    application = FastAPI(
        title="RoundLens API",
        version=resolved_settings.api_version,
        description=(
            "Permission-enforced, spoiler-safe VALORANT match replay and grounded contextual "
            "explanation API (Phase 5)."
        ),
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    @application.middleware("http")
    async def request_guard_middleware(request: Request, call_next):
        rid = uuid.uuid4().hex[:12]
        request.state.request_id = rid

        def reject(status_code: int, error_code: str, message: str) -> JSONResponse:
            return JSONResponse(
                status_code=status_code,
                content=ApiErrorResponse(error_code=error_code, message=message, request_id=rid).model_dump(mode="json"),
                headers={"X-Request-Id": rid},
            )

        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                length = int(content_length)
                if length < 0:
                    raise ValueError("negative content length")
                if length > resolved_settings.max_request_body_bytes:
                    return reject(413, "PAYLOAD_TOO_LARGE", "Request body exceeds configured size limit.")
            except ValueError:
                return reject(400, "INVALID_PARAMETERS", "Malformed Content-Length header.")
        chunks = []
        size = 0
        async for chunk in request.stream():
            size += len(chunk)
            if size > resolved_settings.max_request_body_bytes:
                return reject(413, "PAYLOAD_TOO_LARGE", "Request body exceeds configured size limit.")
            chunks.append(chunk)
        # Starlette's cached request forwards this bounded body to the downstream app.
        request._body = b"".join(chunks)
        response = await call_next(request)
        response.headers["X-Request-Id"] = rid
        return response

    application.add_exception_handler(ApiDomainError, handle_domain_error)
    application.add_exception_handler(RequestValidationError, handle_validation_error)
    application.add_exception_handler(HTTPException, handle_http_exception)
    application.add_exception_handler(Exception, handle_unexpected_error)

    application.include_router(health.router)
    application.include_router(api_v1_router)
    return application


app = create_app()
