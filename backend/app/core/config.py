"""Validated environment-based runtime settings for RoundLens FastAPI backend."""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator

REPO_ROOT = Path(__file__).resolve().parents[3]


def _parse_bool(raw: str | None, *, default: bool) -> bool:
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _parse_origins(raw: str | None) -> list[str]:
    if raw is None or not raw.strip():
        return ["http://localhost:3000"]
    origins = [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]
    if "*" in origins:
        raise ValueError("Wildcard CORS origin '*' is forbidden.")
    return origins or ["http://localhost:3000"]


class AppSettings(BaseModel):
    """Server-owned runtime configuration with safe public defaults."""

    model_config = ConfigDict(extra="forbid")

    app_env: str = "development"
    service_name: str = "roundlens-api"
    api_version: str = "1.0.0"
    backend_host: str = "127.0.0.1"
    backend_port: int = Field(default=8000, ge=1, le=65535)
    cors_allowed_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    demo_dataset_mode: str = "synthetic"
    explanation_runtime_generation_enabled: bool = False
    fresh_generation_enabled: bool = True
    fresh_generation_daily_budget: int = Field(default=30, ge=0, le=5000)
    fresh_generation_client_cooldown_seconds: int = Field(default=60, ge=0, le=3600)
    fresh_generation_round_cooldown_seconds: int = Field(default=30, ge=0, le=3600)
    fresh_generation_max_output_tokens: int = Field(default=512, ge=128, le=2048)
    fresh_generation_max_prompt_chars: int = Field(default=12000, ge=1000, le=50000)
    trust_proxy_headers: bool = False
    trusted_proxy_hops: int = Field(default=1, ge=1, le=5)
    grid_discovery_enabled: bool = False
    grid_central_data_url: str = "https://api-op.grid.gg/central-data/graphql"
    grid_discovery_cache_ttl_seconds: int = Field(default=300, ge=30, le=3600)
    grid_min_refresh_interval_seconds: int = Field(default=30, ge=5, le=300)
    grid_discovery_page_size: int = Field(default=10, ge=1, le=20)
    grid_request_timeout_seconds: float = Field(default=8.0, ge=1.0, le=30.0)
    professional_review_public_enabled: bool = True
    explanation_cache_dir: Path = Field(default=REPO_ROOT / "evaluation" / "cache" / "synthetic")
    restricted_cache_dir: Path = Field(default=REPO_ROOT / "data" / "restricted" / "cache")
    deployable_artifacts_dir: Path = Field(
        default=REPO_ROOT / "data" / "demo" / "precomputed_explanations"
    )
    api_request_timeout_seconds: float = Field(default=12.0, ge=1.0, le=60.0)
    api_rate_limit: int = Field(default=30, ge=1, le=1000)
    api_max_concurrent_generations: int = Field(default=2, ge=1, le=16)
    max_request_body_bytes: int = Field(default=8192, ge=256, le=65536)
    buy_phase_window_seconds: int = Field(default=30, ge=5, le=120)

    @field_validator("cors_allowed_origins")
    @classmethod
    def _reject_wildcard(cls, val: list[str]) -> list[str]:
        if "*" in val:
            raise ValueError("Wildcard CORS origin '*' is forbidden.")
        return val

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> AppSettings:
        """Load validated settings from environment variables without mutating process env."""
        src = env if env is not None else os.environ
        cache_dir_raw = (src.get("EXPLANATION_CACHE_DIR") or "").strip()
        cache_dir = (
            (REPO_ROOT / cache_dir_raw).resolve()
            if cache_dir_raw and not Path(cache_dir_raw).is_absolute()
            else (
                Path(cache_dir_raw).resolve()
                if cache_dir_raw
                else (REPO_ROOT / "evaluation" / "cache" / "synthetic").resolve()
            )
        )
        artifacts_raw = (src.get("DEPLOYABLE_ARTIFACTS_DIR") or "").strip()
        demo_dir_raw = (src.get("DATA_DEMO_DIR") or "").strip()
        if artifacts_raw:
            artifacts_dir = (
                (REPO_ROOT / artifacts_raw).resolve()
                if not Path(artifacts_raw).is_absolute()
                else Path(artifacts_raw).resolve()
            )
        elif demo_dir_raw:
            demo_path = (
                (REPO_ROOT / demo_dir_raw).resolve()
                if not Path(demo_dir_raw).is_absolute()
                else Path(demo_dir_raw).resolve()
            )
            artifacts_dir = (demo_path / "precomputed_explanations").resolve()
        else:
            artifacts_dir = (REPO_ROOT / "data" / "demo" / "precomputed_explanations").resolve()
        return cls(
            app_env=(src.get("APP_ENV") or "development").strip(),
            backend_host=(src.get("BACKEND_HOST") or "127.0.0.1").strip(),
            backend_port=int((src.get("BACKEND_PORT") or "8000").strip()),
            cors_allowed_origins=_parse_origins(src.get("CORS_ALLOWED_ORIGINS")),
            demo_dataset_mode=(src.get("DEMO_DATASET_MODE") or "synthetic").strip().lower(),
            explanation_runtime_generation_enabled=_parse_bool(
                src.get("EXPLANATION_RUNTIME_GENERATION_ENABLED"),
                default=False,
            ),
            fresh_generation_enabled=_parse_bool(
                src.get("FRESH_GENERATION_ENABLED"),
                default=True,
            ),
            fresh_generation_daily_budget=int(
                (src.get("FRESH_GENERATION_DAILY_BUDGET") or "30").strip()
            ),
            fresh_generation_client_cooldown_seconds=int(
                (src.get("FRESH_GENERATION_CLIENT_COOLDOWN_SECONDS") or "60").strip()
            ),
            fresh_generation_round_cooldown_seconds=int(
                (src.get("FRESH_GENERATION_ROUND_COOLDOWN_SECONDS") or "30").strip()
            ),
            fresh_generation_max_output_tokens=int(
                (src.get("FRESH_GENERATION_MAX_OUTPUT_TOKENS") or "512").strip()
            ),
            fresh_generation_max_prompt_chars=int(
                (src.get("FRESH_GENERATION_MAX_PROMPT_CHARS") or "12000").strip()
            ),
            trust_proxy_headers=_parse_bool(
                src.get("TRUST_PROXY_HEADERS"),
                default=False,
            ),
            trusted_proxy_hops=int(
                (src.get("TRUSTED_PROXY_HOPS") or "1").strip()
            ),
            grid_discovery_enabled=_parse_bool(
                src.get("GRID_DISCOVERY_ENABLED"),
                default=False,
            ),
            grid_central_data_url=(
                src.get("GRID_CENTRAL_DATA_URL") or "https://api-op.grid.gg/central-data/graphql"
            ).strip(),
            grid_discovery_cache_ttl_seconds=int(
                (src.get("GRID_DISCOVERY_CACHE_TTL_SECONDS") or "300").strip()
            ),
            grid_min_refresh_interval_seconds=int(
                (src.get("GRID_MIN_REFRESH_INTERVAL_SECONDS") or "30").strip()
            ),
            grid_discovery_page_size=int(
                (src.get("GRID_DISCOVERY_PAGE_SIZE") or "10").strip()
            ),
            grid_request_timeout_seconds=float(
                (src.get("GRID_REQUEST_TIMEOUT_SECONDS") or "8.0").strip()
            ),
            professional_review_public_enabled=_parse_bool(
                src.get("PROFESSIONAL_REVIEW_PUBLIC_ENABLED"),
                default=True,
            ),
            explanation_cache_dir=cache_dir,
            restricted_cache_dir=(REPO_ROOT / "data" / "restricted" / "cache").resolve(),
            deployable_artifacts_dir=artifacts_dir,
            api_request_timeout_seconds=float((src.get("API_REQUEST_TIMEOUT_SECONDS") or "12.0").strip()),
            api_rate_limit=int((src.get("API_RATE_LIMIT") or "30").strip()),
            api_max_concurrent_generations=int((src.get("API_MAX_CONCURRENT_GENERATIONS") or "2").strip()),
            max_request_body_bytes=int((src.get("MAX_REQUEST_BODY_BYTES") or "8192").strip()),
            buy_phase_window_seconds=int((src.get("BUY_PHASE_WINDOW_SECONDS") or "30").strip()),
        )
