"""Demo configuration and showcase jump endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.dependencies import get_replay_service
from app.schemas.api import DemoConfigDto
from app.services.replay_service import ReplayService

router = APIRouter(prefix="/demo", tags=["demo"])


@router.get("", response_model=DemoConfigDto)
def get_demo_config(
    service: ReplayService = Depends(get_replay_service),
) -> DemoConfigDto:
    """Return default synthetic demo replay, curated showcase jumps, and limitations."""
    return service.get_demo_config()
