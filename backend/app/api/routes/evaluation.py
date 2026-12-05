"""Transparent methodology, evaluation, and integration status endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.dependencies import get_replay_service
from app.schemas.api import EvaluationStatusDto, IntegrationStatusResponseDto
from app.services.replay_service import ReplayService

router = APIRouter(prefix="/evaluation", tags=["evaluation"])
integrations_router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.get("", response_model=EvaluationStatusDto)
def get_evaluation_status(
    service: ReplayService = Depends(get_replay_service),
) -> EvaluationStatusDto:
    """Return truthful evaluation metrics and explicit NOT_YET_EVALUATED pending dimensions."""
    return service.get_evaluation_status()


@integrations_router.get("/status", response_model=IntegrationStatusResponseDto)
def get_integration_status(
    service: ReplayService = Depends(get_replay_service),
) -> IntegrationStatusResponseDto:
    """Return real cached provider verification states without polling upstream APIs."""
    return service.get_integration_status()
