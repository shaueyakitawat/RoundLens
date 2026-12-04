"""API exception types and sanitized error handlers."""

from __future__ import annotations

import uuid
from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.schemas.api import ApiErrorResponse


class ApiDomainError(Exception):
    """Controlled domain/governance error carrying explicit HTTP status and safe error_code."""

    def __init__(self, *, status_code: int, error_code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code
        self.message = message


def _request_id(request: Request) -> str:
    rid = getattr(request.state, "request_id", None)
    return str(rid) if rid else uuid.uuid4().hex[:12]


async def handle_domain_error(request: Request, exc: ApiDomainError) -> JSONResponse:
    payload = ApiErrorResponse(
        error_code=exc.error_code,
        message=exc.message,
        request_id=_request_id(request),
    )
    return JSONResponse(status_code=exc.status_code, content=payload.model_dump(mode="json"))


async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    payload = ApiErrorResponse(
        error_code="INVALID_PARAMETERS",
        message="Request parameters or JSON body failed schema validation.",
        request_id=_request_id(request),
    )
    return JSONResponse(status_code=422, content=payload.model_dump(mode="json"))


async def handle_http_exception(request: Request, exc: HTTPException) -> JSONResponse:
    code = "REQUEST_ERROR"
    if exc.status_code == 413:
        code = "PAYLOAD_TOO_LARGE"
    elif exc.status_code == 429:
        code = "RATE_LIMITED"
    elif exc.status_code == 403:
        code = "PERMISSION_DENIED"
    elif exc.status_code == 404:
        code = "NOT_FOUND"
    payload = ApiErrorResponse(
        error_code=code,
        message=str(exc.detail) if isinstance(exc.detail, str) else "Request rejected.",
        request_id=_request_id(request),
    )
    return JSONResponse(status_code=exc.status_code, content=payload.model_dump(mode="json"))


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    payload = ApiErrorResponse(
        error_code="INTERNAL_SERVICE_ERROR",
        message="An internal error prevented completing the request.",
        request_id=_request_id(request),
    )
    return JSONResponse(status_code=500, content=payload.model_dump(mode="json"))
