"""Transparent methodology and evaluation status endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.dependencies import get_replay_service
from app.schemas.api import EvaluationStatusDto
from app.services.replay_service import ReplayService

router = APIRouter(prefix="/evaluation", tags=["evaluation"])


@router.get("", response_model=EvaluationStatusDto)
def get_evaluation_status(
    service: ReplayService = Depends(get_replay_service),
) -> EvaluationStatusDto:
    """Return truthful evaluation metrics and explicit NOT_YET_EVALUATED pending dimensions."""
    return service.get_evaluation_status()
