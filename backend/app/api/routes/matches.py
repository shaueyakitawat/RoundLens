"""Match catalogue and match detail endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.dependencies import get_replay_service
from app.schemas.api import MatchDetailDto, MatchSummaryDto
from app.services.replay_service import ReplayService

router = APIRouter(prefix="/matches", tags=["matches"])


@router.get("", response_model=list[MatchSummaryDto])
def list_matches(
    service: ReplayService = Depends(get_replay_service),
) -> list[MatchSummaryDto]:
    """Return available public-permitted replay matches without future outcomes."""
    return service.list_matches()


@router.get("/{match_id}", response_model=MatchDetailDto)
def get_match_detail(
    match_id: str,
    service: ReplayService = Depends(get_replay_service),
) -> MatchDetailDto:
    """Return permitted match metadata, roster, maps, and replay configuration."""
    return service.get_match_detail(match_id)
