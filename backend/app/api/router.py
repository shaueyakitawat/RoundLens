"""API router aggregating versioned v1 endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import demo, evaluation, explanations, matches, round_review, rounds

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(matches.router)
api_v1_router.include_router(rounds.router)
api_v1_router.include_router(explanations.router)
api_v1_router.include_router(explanations.fresh_router)
api_v1_router.include_router(demo.router)
api_v1_router.include_router(evaluation.router)
api_v1_router.include_router(evaluation.integrations_router)
api_v1_router.include_router(round_review.router)
