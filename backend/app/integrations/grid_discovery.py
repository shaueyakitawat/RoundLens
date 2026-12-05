"""Read-only GRID Open Access Central Data discovery client with caching and rate protection."""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from typing import Any

import httpx2 as httpx
from pydantic import BaseModel, ConfigDict, Field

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


def _normalize_team_token(raw: str) -> str:
    return "".join(ch for ch in raw.lower() if ch.isalnum())


class GridMatchDiscoveryClient:
    """Bounded read-only GRID Central Data client (no File Download or WebSocket bypass)."""

    def __init__(
        self,
        *,
        endpoint_url: str,
        api_key: str,
        enabled: bool,
        cache_ttl_seconds: int,
        page_size: int,
        timeout_seconds: float,
        guard: FreshGenerationGuard,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._endpoint_url = endpoint_url
        self._api_key = api_key.strip()
        self._enabled = enabled
        self._cache_ttl = max(30, cache_ttl_seconds)
        self._page_size = max(1, min(20, page_size))
        self._timeout = max(1.0, timeout_seconds)
        self._guard = guard
        self._injected_client = http_client
        self._cached_response: GridDiscoveryResponseDto | None = None
        self._cached_at_mono: float = 0.0
        self._inflight_task: asyncio.Task[GridDiscoveryResponseDto] | None = None

    def _find_matching_review(
        self,
        team_names: list[str],
        available_reviews: list[tuple[str, str, list[str]]],
    ) -> tuple[str | None, str | None]:
        """Match discovered GRID series to an authorized RoundLens review only when all team names agree."""
        norm_discovered = {_normalize_team_token(n) for n in team_names if n}
        if len(norm_discovered) < 2:
            return None, None
        for match_id, map_id, rev_teams in available_reviews:
            norm_rev = {_normalize_team_token(n) for n in rev_teams if n}
            if norm_rev and norm_rev == norm_discovered:
                return match_id, map_id
        return None, None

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
    ) -> GridDiscoveryResponseDto:
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        fetched_iso = now_dt.isoformat()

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
            self._guard.record_grid_failure(
                state="rate_limited",
                reason="GRID Central Data rate limit reached (HTTP 429).",
            )
            return self._fallback_response(
                status="rate_limited",
                message="GRID Open Access rate limit reached; try again shortly.",
                fetched_iso=fetched_iso,
            )

        if resp.status_code in {401, 403}:
            self._guard.record_grid_failure(
                state="unavailable",
                reason=f"GRID authentication or authorization failed (HTTP {resp.status_code}).",
            )
            return self._fallback_response(
                status="unavailable",
                message="GRID authentication could not be verified for this environment.",
                fetched_iso=fetched_iso,
            )

        if resp.status_code >= 400:
            self._guard.record_grid_failure(
                state="unavailable",
                reason=f"GRID Central Data returned HTTP {resp.status_code}.",
            )
            return self._fallback_response(
                status="unavailable",
                message="GRID Central Data service is temporarily unavailable.",
                fetched_iso=fetched_iso,
            )

        payload: dict[str, Any] = resp.json()
        if payload.get("errors"):
            err_msg = str((payload["errors"][0] or {}).get("message") or "GraphQL query error")
            self._guard.record_grid_failure(state="unavailable", reason=err_msg[:180])
            return self._fallback_response(
                status="unavailable",
                message="GRID Central Data returned an invalid query response.",
                fetched_iso=fetched_iso,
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
            rev_match_id, rev_map_id = self._find_matching_review(
                [t.name for t in team_dtos],
                available_reviews,
            )
            series_items.append(
                GridDiscoveredSeriesDto(
                    series_id=node.id,
                    tournament_name=node.tournament.name if node.tournament else "VALORANT Esports",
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

    def _fallback_response(
        self,
        *,
        status: str,
        message: str,
        fetched_iso: str,
    ) -> GridDiscoveryResponseDto:
        if self._cached_response is not None:
            return self._cached_response.model_copy(
                update={
                    "status": status,
                    "cached": True,
                    "message": message,
                }
            )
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
    ) -> GridDiscoveryResponseDto:
        """Return bounded cached or fresh GRID VALORANT match metadata cleanly."""
        now_iso = datetime.now(timezone.utc).isoformat()
        if not self._enabled or not self._api_key:
            return GridDiscoveryResponseDto(
                status="not_configured",
                total_series_reported=None,
                series=[],
                cached=False,
                fetched_at=now_iso,
                attribution=GRID_ATTRIBUTION_TEXT,
                message="GRID discovery is disabled or GRID_API_KEY is not configured.",
            )

        if (
            not force_refresh
            and self._cached_response is not None
            and (time.monotonic() - self._cached_at_mono) < self._cache_ttl
        ):
            return self._cached_response.model_copy(update={"cached": True})

        if self._inflight_task is not None:
            return await self._inflight_task

        async def _run() -> GridDiscoveryResponseDto:
            try:
                return await self._query_upstream(available_reviews)
            except (httpx.TimeoutException, httpx.TransportError, ValueError):
                self._guard.record_grid_failure(
                    state="unavailable",
                    reason="Network timeout or invalid payload from GRID Central Data.",
                )
                return self._fallback_response(
                    status="unavailable",
                    message="GRID Central Data is temporarily unreachable.",
                    fetched_iso=now_iso,
                )

        task = asyncio.create_task(_run())
        self._inflight_task = task
        try:
            return await task
        finally:
            self._inflight_task = None
