"""Completed-round pro match review endpoints (separate from synthetic replay)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.dependencies import get_replay_service
from app.schemas.api import RoundReviewMapDetailDto, RoundReviewMatchSummaryDto
from app.services.replay_service import ReplayService

router = APIRouter(prefix="/round-review", tags=["round-review"])


@router.get("/matches", response_model=list[RoundReviewMatchSummaryDto])
def list_round_review_matches(
    service: ReplayService = Depends(get_replay_service),
) -> list[RoundReviewMatchSummaryDto]:
    """List verified completed-round aggregate review matches (no chronological replay)."""
    return service.list_round_review_matches()


@router.get(
    "/matches/{match_id}/maps/{map_id}",
    response_model=RoundReviewMapDetailDto,
)
def get_round_review_map(
    match_id: str,
    map_id: str,
    service: ReplayService = Depends(get_replay_service),
) -> RoundReviewMapDetailDto:
    """Return completed-round triggers, facts, and deterministic explanations for one VCT Reference map."""
    return service.get_round_review_map(match_id, map_id)
