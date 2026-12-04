"""Health & readiness endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.dependencies import get_repository, get_settings
from app.core.config import AppSettings
from app.repositories.dataset_repository import DatasetRepository
from app.schemas.api import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(
    settings: AppSettings = Depends(get_settings),
    repository: DatasetRepository = Depends(get_repository),
) -> HealthResponse:
    """Return lightweight service & dataset readiness status without external AI calls."""
    return HealthResponse(
        service_name=settings.service_name,
        api_version=settings.api_version,
        status="ok" if repository.ready else "degraded",
        repository_ready=repository.ready,
        permitted_dataset_count=len(repository.permitted_datasets),
        runtime_generation_enabled=settings.explanation_runtime_generation_enabled,
    )
