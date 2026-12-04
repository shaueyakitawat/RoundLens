"""Completed-round explanation endpoint."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path

from app.api.dependencies import get_replay_service
from app.schemas.api import ExplanationDeliverableDto, ExplanationRequestDto
from app.services.replay_service import ReplayService

router = APIRouter(prefix="/matches/{match_id}/maps/{map_id}/rounds", tags=["explanations"])


@router.post("/{round_number}/explanation", response_model=ExplanationDeliverableDto)
async def get_round_explanation(
    match_id: str,
    map_id: str,
    round_number: Annotated[int, Path(ge=1)],
    body: ExplanationRequestDto,
    service: ReplayService = Depends(get_replay_service),
) -> ExplanationDeliverableDto:
    """Return validated explanation (cache-first by default; zero AI calls on normal/insufficient/active)."""
    return await service.get_round_explanation(
        match_id,
        map_id,
        round_number,
        playback_context=body.playback_context,
    )
