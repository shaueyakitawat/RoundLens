"""Completed-round explanation and controlled fresh-generation endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request

from app.api.dependencies import get_replay_service
from app.schemas.api import (
    ExplanationDeliverableDto,
    ExplanationRequestDto,
    FreshRegenerateRequestDto,
    FreshRegenerateResponseDto,
)
from app.services.replay_service import ReplayService

router = APIRouter(prefix="/matches/{match_id}/maps/{map_id}/rounds", tags=["explanations"])
fresh_router = APIRouter(prefix="/explanations", tags=["explanations"])


def _client_key_from_request(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "").strip()
    if forwarded:
        first_hop = forwarded.split(",", 1)[0].strip()
        if first_hop:
            return first_hop
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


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


@fresh_router.post("/regenerate", response_model=FreshRegenerateResponseDto)
async def regenerate_round_explanation(
    request: Request,
    body: FreshRegenerateRequestDto,
    service: ReplayService = Depends(get_replay_service),
) -> FreshRegenerateResponseDto:
    """Run controlled fresh Gemini inference on an eligible synthetic round with strict safety/budget bounds."""
    return await service.regenerate_round_explanation(
        match_id=body.match_id,
        map_id=body.map_id,
        round_number=body.round_number,
        playback_context=body.playback_context,
        client_key=_client_key_from_request(request),
    )
