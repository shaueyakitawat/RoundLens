"""FastAPI dependency providers backed by server-owned app state."""

from __future__ import annotations

from fastapi import Request

from app.core.config import AppSettings
from app.repositories.dataset_repository import DatasetRepository
from app.services.replay_service import ReplayService


def get_settings(request: Request) -> AppSettings:
    return request.app.state.settings


def get_repository(request: Request) -> DatasetRepository:
    return request.app.state.repository


def get_replay_service(request: Request) -> ReplayService:
    return request.app.state.replay_service
