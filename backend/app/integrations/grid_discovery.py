"""Read-only GRID Open Access Central Data discovery client with caching and rate protection."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import httpx2 as httpx
from pydantic import BaseModel, ConfigDict, Field

from app.ai.prompts import sanitize_error_text
from app.schemas.api import (
    GridDiscoveredSeriesDto,
    GridDiscoveredTeamDto,
    GridDiscoveryResponseDto,
)
from app.services.fresh_generation_guard import FreshGenerationGuard

GRID_ATTRIBUTION_TEXT = (
    "Metadata retrieved via GRID Open Access Central Data GraphQL (https://docs.grid.gg/). "
    "Event-level File Download and Series Events WebSocket remain unavailable on Open Access; "
    "no GRID data is transmitted to external AI models."
)

VALORANT_DISCOVERY_QUERY = """
query DiscoverRecentValorantSeries($first: Int!, $lte: String!) {
  allSeries(
    first: $first
    filter: { titleId: 6, types: ESPORTS, startTimeScheduled: { lte: $lte } }
    orderBy: StartTimeScheduled
    orderDirection: DESC
  ) {
    totalCount
    edges {
      node {
        id
        startTimeScheduled
        type
        tournament { id name }
        format { name nameShortened }
        teams {
          baseInfo { id name nameShortened }
        }
      }
    }
  }
}
""".strip()


class _GridBaseInfoNode(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    name: str
    nameShortened: str | None = None


class _GridTeamWrapper(BaseModel):
    model_config = ConfigDict(extra="ignore")

    baseInfo: _GridBaseInfoNode


class _GridTournamentNode(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str | None = None
    name: str


class _GridFormatNode(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str | None = None
    nameShortened: str | None = None


class _GridSeriesNode(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    startTimeScheduled: str | None = None
    type: str | None = None
    tournament: _GridTournamentNode | None = None
    format: _GridFormatNode | None = None
    teams: list[_GridTeamWrapper] = Field(default_factory=list)


def _normalize_token(raw: str) -> str:
    return "".join(ch for ch in raw.lower() if ch.isalnum())


def _parse_iso_date(raw: str | None) -> date | None:
    if not raw:
        return None
    text = raw.strip()
    if len(text) >= 10:
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def _parse_retry_after_seconds(header_val: str | None, *, default: int = 60) -> int:
    if not header_val:
        return default
    raw = header_val.strip()
    if raw.isdigit():
        return max(15, min(300, int(raw)))
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        delta = int((dt - datetime.now(timezone.utc)).total_seconds() + 0.999)
        return max(15, min(300, delta))
    except Exception:
        return default


@dataclass(frozen=True)
class VerifiedGridReviewMapping:
    """Explicitly validated cross-provider mapping between a GRID series and a local VCT review."""

    grid_series_id: str
    review_match_id: str
    review_map_id: str
    team_names: tuple[str, ...]
    tournament_name: str | None = None
    match_date: str | None = None  # ISO YYYY-MM-DD


# Deliberately empty until cross-provider GRID <-> VCT Reference series IDs are independently verified.
VERIFIED_GRID_REVIEW_MAPPINGS: dict[str, VerifiedGridReviewMapping] = {}


class GridMatchDiscoveryClient:
    """Bounded read-only GRID Central Data client (no File Download or WebSocket bypass)."""

    def __init__(
        self,
        *,
        endpoint_url: str,
        api_key: str,
        enabled: bool,
        cache_ttl_seconds: int,
        min_refresh_interval_seconds: int = 30,
        page_size: int,
        timeout_seconds: float,
        guard: FreshGenerationGuard,
        verified_review_mappings: dict[str, VerifiedGridReviewMapping] | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._endpoint_url = endpoint_url
        self._api_key = api_key.strip()
        self._enabled = enabled
        self._cache_ttl = max(30, cache_ttl_seconds)
        self._min_refresh_interval = max(5, min_refresh_interval_seconds)
        self._page_size = max(1, min(20, page_size))
        self._timeout = max(1.0, timeout_seconds)
        self._guard = guard
        self._verified_mappings = (
            dict(verified_review_mappings)
            if verified_review_mappings is not None
            else dict(VERIFIED_GRID_REVIEW_MAPPINGS)
        )
        self._injected_client = http_client
        self._cached_response: GridDiscoveryResponseDto | None = None
        self._cached_at_mono: float = 0.0
        self._last_upstream_attempt_mono: float = 0.0
        self._backoff_until_mono: float = 0.0
        self._last_backoff_status: str = "unavailable"
        self._last_backoff_message: str = "GRID Central Data service is temporarily unavailable."
        self._inflight_task: asyncio.Task[GridDiscoveryResponseDto] | None = None

    def _find_matching_review(
        self,
        *,
        grid_series_id: str,
        tournament_name: str | None,
        scheduled_start: str | None,
        team_names: list[str],
        available_reviews: list[tuple[str, str, list[str]]],
        review_links_enabled: bool,
    ) -> tuple[str | None, str | None]:
        """Match discovered GRID series ONLY via explicit verified mapping + metadata cross-checks."""
        if not review_links_enabled:
            return None, None
        mapping = self._verified_mappings.get(grid_series_id)
        if mapping is None:
            # Never infer cross-provider series identity from team names alone.
            return None, None

        loaded_pairs = {(match_id, map_id) for match_id, map_id, _ in available_reviews}
        if (mapping.review_match_id, mapping.review_map_id) not in loaded_pairs:
            return None, None

        norm_discovered_teams = {_normalize_token(n) for n in team_names if n}
        norm_expected_teams = {_normalize_token(n) for n in mapping.team_names if n}
        if len(norm_expected_teams) < 2 or norm_discovered_teams != norm_expected_teams:
            return None, None

        if mapping.tournament_name and tournament_name:
            exp_tourn = _normalize_token(mapping.tournament_name)
            disc_tourn = _normalize_token(tournament_name)
            if exp_tourn and disc_tourn and exp_tourn != disc_tourn:
                return None, None

        if mapping.match_date and scheduled_start:
            exp_date = _parse_iso_date(mapping.match_date)
            disc_date = _parse_iso_date(scheduled_start)
            if exp_date is not None and disc_date is not None:
                if abs((disc_date - exp_date).days) > 1:
                    return None, None

        return mapping.review_match_id, mapping.review_map_id

    @staticmethod
    def _derive_match_status(start_iso: str | None) -> str:
        if not start_iso:
            return "Metadata only (schedule unavailable)"
        try:
            dt = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
            if dt > datetime.now(timezone.utc):
                return "Upcoming scheduled series"
            return "Scheduled start passed (metadata only)"
        except ValueError:
            return "Metadata only"

    async def _query_upstream(
        self,
        available_reviews: list[tuple[str, str, list[str]]],
        *,
        review_links_enabled: bool,
    ) -> GridDiscoveryResponseDto:
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        fetched_iso = now_dt.isoformat()
        self._last_upstream_attempt_mono = time.monotonic()

        async def _post(client: httpx.AsyncClient) -> httpx.Response:
            return await client.post(
                self._endpoint_url,
                headers={
                    "x-api-key": self._api_key,
                    "Content-Type": "application/json",
                },
                json={
                    "query": VALORANT_DISCOVERY_QUERY,
                    "variables": {"first": self._page_size, "lte": now_iso},
                },
                timeout=self._timeout,
            )

        if self._injected_client is not None:
            resp = await _post(self._injected_client)
        else:
            async with httpx.AsyncClient() as client:
                resp = await _post(client)

        if resp.status_code == 429:
            retry_after = _parse_retry_after_seconds(resp.headers.get("retry-after"), default=60)
            msg = f"GRID Open Access rate limit reached; retry after {retry_after}s."
            self._set_backoff(status="rate_limited", message=msg, seconds=retry_after)
            self._guard.record_grid_failure(
                state="rate_limited",
                reason=sanitize_error_text(f"GRID Central Data rate limit reached (HTTP 429; backoff {retry_after}s)."),
            )
            return self._fallback_response(
                status="rate_limited",
                message=msg,
                fetched_iso=fetched_iso,
                review_links_enabled=review_links_enabled,
            )

        if resp.status_code in {401, 403}:
            msg = "GRID authentication could not be verified for this environment."
            self._set_backoff(status="unavailable", message=msg, seconds=60)
            self._guard.record_grid_failure(
                state="unavailable",
                reason=sanitize_error_text(f"GRID authentication or authorization failed (HTTP {resp.status_code})."),
            )
            return self._fallback_response(
                status="unavailable",
                message=msg,
                fetched_iso=fetched_iso,
                review_links_enabled=review_links_enabled,
            )

        if resp.status_code >= 400:
            msg = "GRID Central Data service is temporarily unavailable."
            self._set_backoff(status="unavailable", message=msg, seconds=30)
            self._guard.record_grid_failure(
                state="unavailable",
                reason=sanitize_error_text(f"GRID Central Data returned HTTP {resp.status_code}."),
            )
            return self._fallback_response(
                status="unavailable",
                message=msg,
                fetched_iso=fetched_iso,
                review_links_enabled=review_links_enabled,
            )

        payload: dict[str, Any] = resp.json()
        if payload.get("errors"):
            raw_err = str((payload["errors"][0] or {}).get("message") or "GraphQL query error")
            safe_err = sanitize_error_text(raw_err)[:140]
            msg = "GRID Central Data returned an invalid query response."
            self._set_backoff(status="unavailable", message=msg, seconds=30)
            self._guard.record_grid_failure(
                state="unavailable",
                reason=f"GRID GraphQL error: {safe_err}" if safe_err else msg,
            )
            return self._fallback_response(
                status="unavailable",
                message=msg,
                fetched_iso=fetched_iso,
                review_links_enabled=review_links_enabled,
            )

        all_series = (payload.get("data") or {}).get("allSeries") or {}
        total_count = int(all_series.get("totalCount") or 0)
        edges = all_series.get("edges") or []

        series_items: list[GridDiscoveredSeriesDto] = []
        for edge in edges:
            raw_node = (edge or {}).get("node")
            if not raw_node:
                continue
            node = _GridSeriesNode.model_validate(raw_node)
            if (node.type or "ESPORTS").upper() != "ESPORTS":
                continue
            team_dtos = [
                GridDiscoveredTeamDto(
                    team_id=tw.baseInfo.id,
                    name=tw.baseInfo.name,
                    short_name=tw.baseInfo.nameShortened,
                )
                for tw in node.teams
                if tw.baseInfo and tw.baseInfo.name
            ]
            # Prefer real named teams rather than TBD bracket placeholders when present
            if any(t.name.upper().startswith("TBD") for t in team_dtos) and len(edges) > 4:
                continue
            tournament_label = node.tournament.name if node.tournament else "VALORANT Esports"
            rev_match_id, rev_map_id = self._find_matching_review(
                grid_series_id=node.id,
                tournament_name=node.tournament.name if node.tournament else None,
                scheduled_start=node.startTimeScheduled,
                team_names=[t.name for t in team_dtos],
                available_reviews=available_reviews,
                review_links_enabled=review_links_enabled,
            )
            series_items.append(
                GridDiscoveredSeriesDto(
                    series_id=node.id,
                    tournament_name=tournament_label,
                    teams=team_dtos,
                    scheduled_start=node.startTimeScheduled,
                    match_status=self._derive_match_status(node.startTimeScheduled),
                    series_format=(
                        node.format.nameShortened or node.format.name if node.format else None
                    ),
                    review_available=bool(rev_match_id and rev_map_id),
                    review_match_id=rev_match_id,
                    review_map_id=rev_map_id,
                    review_status_label=(
                        "Authorized completed-round review available"
                        if rev_match_id and rev_map_id
                        else "Round-level evidence unavailable"
                    ),
                )
            )

        self._backoff_until_mono = 0.0
        self._guard.record_grid_success(series_count=total_count or len(series_items))
        out = GridDiscoveryResponseDto(
            status="verified",
            total_series_reported=total_count,
            series=series_items[: self._page_size],
            cached=False,
            fetched_at=fetched_iso,
            attribution=GRID_ATTRIBUTION_TEXT,
            message=(
                f"Retrieved {len(series_items[: self._page_size])} recent VALORANT series from GRID Central Data."
            ),
        )
        self._cached_response = out
        self._cached_at_mono = time.monotonic()
        return out

    def _set_backoff(self, *, status: str, message: str, seconds: int) -> None:
        self._backoff_until_mono = time.monotonic() + max(5, seconds)
        self._last_backoff_status = status
        self._last_backoff_message = message

    @staticmethod
    def _apply_review_policy(
        response: GridDiscoveryResponseDto,
        *,
        review_links_enabled: bool,
    ) -> GridDiscoveryResponseDto:
        if review_links_enabled:
            return response
        stripped = [
            item.model_copy(
                update={
                    "review_available": False,
                    "review_match_id": None,
                    "review_map_id": None,
                    "review_status_label": "Round-level evidence unavailable",
                }
            )
            for item in response.series
        ]
        return response.model_copy(update={"series": stripped})

    def _fallback_response(
        self,
        *,
        status: str,
        message: str,
        fetched_iso: str,
        review_links_enabled: bool = True,
    ) -> GridDiscoveryResponseDto:
        if self._cached_response is not None:
            copied = self._cached_response.model_copy(
                update={
                    "status": status,
                    "cached": True,
                    "message": message,
                }
            )
            return self._apply_review_policy(copied, review_links_enabled=review_links_enabled)
        return GridDiscoveryResponseDto(
            status=status,
            total_series_reported=None,
            series=[],
            cached=False,
            fetched_at=fetched_iso,
            attribution=GRID_ATTRIBUTION_TEXT,
            message=message,
        )

    async def discover_series(
        self,
        *,
        available_reviews: list[tuple[str, str, list[str]]],
        force_refresh: bool = False,
        review_links_enabled: bool = True,
    ) -> GridDiscoveryResponseDto:
        """Return bounded cached or fresh GRID VALORANT match metadata cleanly."""
        now_iso = datetime.now(timezone.utc).isoformat()
        if not self._enabled:
            return GridDiscoveryResponseDto(
                status="not_configured",
                total_series_reported=None,
                series=[],
                cached=False,
                fetched_at=now_iso,
                attribution=GRID_ATTRIBUTION_TEXT,
                message=(
                    "GRID public metadata discovery is disabled pending verified GRID Open Access "
                    "public-display/redistribution permission."
                ),
            )
        if not self._api_key:
            return GridDiscoveryResponseDto(
                status="not_configured",
                total_series_reported=None,
                series=[],
                cached=False,
                fetched_at=now_iso,
                attribution=GRID_ATTRIBUTION_TEXT,
                message="GRID discovery is disabled or GRID_API_KEY is not configured.",
            )

        if self._inflight_task is not None:
            joined = await self._inflight_task
            return self._apply_review_policy(joined, review_links_enabled=review_links_enabled)

        now_m = time.monotonic()
        if now_m < self._backoff_until_mono:
            return self._fallback_response(
                status=self._last_backoff_status,
                message=self._last_backoff_message,
                fetched_iso=now_iso,
                review_links_enabled=review_links_enabled,
            )

        within_ttl = (
            self._cached_response is not None
            and (now_m - self._cached_at_mono) < self._cache_ttl
        )
        within_min_refresh = (
            self._last_upstream_attempt_mono > 0.0
            and (now_m - self._last_upstream_attempt_mono) < self._min_refresh_interval
        )

        if (not force_refresh and within_ttl) or (force_refresh and within_min_refresh and self._cached_response is not None):
            cached = self._cached_response.model_copy(update={"cached": True})  # type: ignore[union-attr]
            return self._apply_review_policy(cached, review_links_enabled=review_links_enabled)

        if force_refresh and within_min_refresh and self._cached_response is None:
            wait_s = max(1, int(self._min_refresh_interval - (now_m - self._last_upstream_attempt_mono) + 0.999))
            return GridDiscoveryResponseDto(
                status="rate_limited",
                total_series_reported=None,
                series=[],
                cached=False,
                fetched_at=now_iso,
                attribution=GRID_ATTRIBUTION_TEXT,
                message=f"GRID refresh cooldown active ({wait_s}s remaining).",
            )

        async def _run() -> GridDiscoveryResponseDto:
            try:
                return await self._query_upstream(
                    available_reviews,
                    review_links_enabled=review_links_enabled,
                )
            except (httpx.TimeoutException, httpx.TransportError, ValueError):
                msg = "GRID Central Data is temporarily unreachable."
                self._set_backoff(status="unavailable", message=msg, seconds=30)
                self._guard.record_grid_failure(
                    state="unavailable",
                    reason="Network timeout or invalid payload from GRID Central Data.",
                )
                return self._fallback_response(
                    status="unavailable",
                    message=msg,
                    fetched_iso=now_iso,
                    review_links_enabled=review_links_enabled,
                )

        task = asyncio.create_task(_run())
        self._inflight_task = task
        try:
            return await task
        finally:
            if self._inflight_task is task:
                self._inflight_task = None
