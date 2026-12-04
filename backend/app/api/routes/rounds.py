"""Round navigation, pre-round state, chronological events, and completed-round analysis endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.api.dependencies import get_replay_service
from app.schemas.api import (
    CompletedRoundAnalysisDto,
    PlaybackContext,
    RoundEventsResponse,
    RoundNavigationResponse,
    RoundStartStateDto,
)
from app.services.replay_service import ReplayService

router = APIRouter(prefix="/matches/{match_id}/maps/{map_id}/rounds", tags=["rounds"])


@router.get("", response_model=RoundNavigationResponse)
def list_rounds(
    match_id: str,
    map_id: str,
    service: ReplayService = Depends(get_replay_service),
) -> RoundNavigationResponse:
    """Return spoiler-safe round navigation metadata (omits winners, triggers, and explanations)."""
    return service.get_round_navigation(match_id, map_id)


@router.get("/{round_number}", response_model=RoundStartStateDto)
def get_round_start_state(
    match_id: str,
    map_id: str,
    round_number: Annotated[int, Path(ge=1)],
    service: ReplayService = Depends(get_replay_service),
) -> RoundStartStateDto:
    """Return pre-round state, roster, equipment, clock availability, and data limitations."""
    return service.get_round_start_state(match_id, map_id, round_number)


@router.get("/{round_number}/events", response_model=RoundEventsResponse)
def get_round_events(
    match_id: str,
    map_id: str,
    round_number: Annotated[int, Path(ge=1)],
    cursor: Annotated[int | None, Query(ge=0)] = None,
    after_cursor: Annotated[int | None, Query(ge=0)] = None,
    service: ReplayService = Depends(get_replay_service),
) -> RoundEventsResponse:
    """Return chronological competitive gameplay events up to cursor (or slice after_cursor..cursor)."""
    return service.get_round_events(
        match_id,
        map_id,
        round_number,
        cursor=cursor,
        after_cursor=after_cursor,
    )


@router.get("/{round_number}/analysis", response_model=CompletedRoundAnalysisDto)
def get_round_analysis(
    match_id: str,
    map_id: str,
    round_number: Annotated[int, Path(ge=1)],
    playback_context: PlaybackContext = PlaybackContext.ROUND_ACTIVE,
    service: ReplayService = Depends(get_replay_service),
) -> CompletedRoundAnalysisDto:
    """Return completed-round classification & evidence (withheld cleanly when ROUND_ACTIVE)."""
    return service.get_round_analysis(
        match_id, map_id, round_number, playback_context=playback_context
    )
