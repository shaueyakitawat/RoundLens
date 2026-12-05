"""Phase 3 unit tests for GRID Open Access Central Data discovery, caching, and safety."""

from __future__ import annotations

import asyncio
from pathlib import Path

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import AppSettings
from app.integrations.grid_discovery import GridMatchDiscoveryClient, VerifiedGridReviewMapping
from app.main import create_app
from app.services.fresh_generation_guard import FreshGenerationGuard


def _make_guard(tmp_path: Path, *, grid_configured: bool = True) -> FreshGenerationGuard:
    return FreshGenerationGuard(
        state_path=tmp_path / "budget.json",
        daily_budget=30,
        client_cooldown_seconds=60,
        round_cooldown_seconds=30,
        gemini_configured=False,
        gemini_runtime_enabled=False,
        gemini_model_id="gemini-2.5-flash",
        grid_configured=grid_configured,
    )


@pytest.mark.anyio
async def test_grid_discovery_requires_verified_series_mapping_never_team_names_alone(tmp_path: Path) -> None:
    calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        assert request.headers["x-api-key"] == "mock-grid-key"
        return httpx.Response(
            200,
            json={
                "data": {
                    "allSeries": {
                        "totalCount": 7187,
                        "edges": [
                            {
                                "node": {
                                    "id": "3024689",
                                    "startTimeScheduled": "2026-12-05T08:00:00Z",
                                    "type": "ESPORTS",
                                    "tournament": {"id": "833", "name": "Korea Qualifier Playoffs"},
                                    "format": {"name": "best-of-5", "nameShortened": "Bo5"},
                                    "teams": [
                                        {"baseInfo": {"id": "1", "name": "Not Outdone Anywhere", "nameShortened": "NOA"}},
                                        {"baseInfo": {"id": "2", "name": "VARREL", "nameShortened": "VL"}},
                                    ],
                                }
                            },
                            {
                                "node": {
                                    "id": "999001",
                                    "startTimeScheduled": "2026-04-12T10:00:00Z",
                                    "type": "ESPORTS",
                                    "tournament": {"id": "710", "name": "VCT Americas Stage 1"},
                                    "format": {"name": "best-of-3", "nameShortened": "Bo3"},
                                    "teams": [
                                        {"baseInfo": {"id": "120", "name": "100 Thieves", "nameShortened": "100T"}},
                                        {"baseInfo": {"id": "11058", "name": "G2 Esports", "nameShortened": "G2"}},
                                    ],
                                }
                            },
                            {
                                "node": {
                                    "id": "grid-series-champions-r1",
                                    "startTimeScheduled": "2026-10-08T10:00:00Z",
                                    "type": "ESPORTS",
                                    "tournament": {"id": "900", "name": "Valorant Champions 2026"},
                                    "format": {"name": "best-of-3", "nameShortened": "Bo3"},
                                    "teams": [
                                        {"baseInfo": {"id": "120", "name": "100 Thieves", "nameShortened": "100T"}},
                                        {"baseInfo": {"id": "11058", "name": "G2 Esports", "nameShortened": "G2"}},
                                    ],
                                }
                            },
                        ],
                    }
                }
            },
        )

    verified_map = {
        "grid-series-champions-r1": VerifiedGridReviewMapping(
            grid_series_id="grid-series-champions-r1",
            review_match_id="match:vctref:754730",
            review_map_id="map:vctref:283266",
            team_names=("100 Thieves", "G2 Esports"),
            tournament_name="Valorant Champions 2026",
            match_date="2026-10-08",
        )
    }

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as http_client:
        guard = _make_guard(tmp_path)
        client = GridMatchDiscoveryClient(
            endpoint_url="https://api-op.grid.gg/central-data/graphql",
            api_key="mock-grid-key",
            enabled=True,
            cache_ttl_seconds=300,
            min_refresh_interval_seconds=30,
            page_size=10,
            timeout_seconds=5.0,
            guard=guard,
            verified_review_mappings=verified_map,
            http_client=http_client,
        )

        reviews = [("match:vctref:754730", "map:vctref:283266", ["100 Thieves", "G2 Esports"])]
        res1 = await client.discover_series(available_reviews=reviews, review_links_enabled=True)
        assert res1.status == "verified"
        assert res1.cached is False
        assert res1.total_series_reported == 7187
        assert len(res1.series) == 3

        # Repeated matchup in Stage 1 (same team names, unverified series ID) must NOT link
        repeated = next(s for s in res1.series if s.series_id == "999001")
        assert repeated.review_available is False
        assert repeated.review_match_id is None
        assert repeated.review_status_label == "Round-level evidence unavailable"

        # Explicitly verified cross-provider series + tournament + date DOES link
        verified = next(s for s in res1.series if s.series_id == "grid-series-champions-r1")
        assert verified.review_available is True
        assert verified.review_match_id == "match:vctref:754730"
        assert guard.verification_snapshot().grid_state == "verified"

        # When PROFESSIONAL_REVIEW_PUBLIC_ENABLED=false, cached responses also strip review links
        res_disabled = await client.discover_series(available_reviews=[], review_links_enabled=False)
        assert res_disabled.cached is True
        assert all(not item.review_available and item.review_match_id is None for item in res_disabled.series)
        assert calls == 1


@pytest.mark.anyio
async def test_grid_discovery_blocks_refresh_abuse_respects_retry_after_and_sanitizes_errors(tmp_path: Path) -> None:
    calls = 0
    mode = "ok"

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.02)
        if mode == "429":
            return httpx.Response(429, headers={"Retry-After": "45"}, json={"error": "quota"})
        if mode == "graphql_secret":
            return httpx.Response(200, json={"errors": [{"message": "upstream failure api_key=dummy-grid-secret-value"}]})
        return httpx.Response(
            200,
            json={
                "data": {
                    "allSeries": {
                        "totalCount": 50,
                        "edges": [],
                    }
                }
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as hc:
        guard = _make_guard(tmp_path)
        client = GridMatchDiscoveryClient(
            endpoint_url="https://api-op.grid.gg/central-data/graphql",
            api_key="k",
            enabled=True,
            cache_ttl_seconds=300,
            min_refresh_interval_seconds=30,
            page_size=10,
            timeout_seconds=5.0,
            guard=guard,
            http_client=hc,
        )

        # Concurrent requests deduplicate into a single upstream query
        r_a, r_b = await asyncio.gather(
            client.discover_series(available_reviews=[]),
            client.discover_series(available_reviews=[], force_refresh=True),
        )
        assert calls == 1
        assert r_a.status == "verified"
        assert r_b.status == "verified"

        # Subsequent ?refresh=true inside min_refresh_interval_seconds must NOT hit upstream
        r_bypass = await client.discover_series(available_reviews=[], force_refresh=True)
        assert calls == 1
        assert r_bypass.cached is True

    # HTTP 429 Retry-After enforces failure backoff across force_refresh
    mode = "429"
    calls = 0
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as hc:
        guard_rl = _make_guard(tmp_path)
        client_rl = GridMatchDiscoveryClient(
            endpoint_url="https://api-op.grid.gg/central-data/graphql",
            api_key="k",
            enabled=True,
            cache_ttl_seconds=300,
            min_refresh_interval_seconds=5,
            page_size=10,
            timeout_seconds=5.0,
            guard=guard_rl,
            http_client=hc,
        )
        first_rl = await client_rl.discover_series(available_reviews=[])
        assert first_rl.status == "rate_limited"
        assert "45s" in first_rl.message
        second_rl = await client_rl.discover_series(available_reviews=[], force_refresh=True)
        assert second_rl.status == "rate_limited"
        assert calls == 1  # Backoff blocked second upstream attempt

    # Upstream GraphQL errors are sanitized before recording or returning
    mode = "graphql_secret"
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as hc:
        guard_err = _make_guard(tmp_path)
        client_err = GridMatchDiscoveryClient(
            endpoint_url="https://api-op.grid.gg/central-data/graphql",
            api_key="k",
            enabled=True,
            cache_ttl_seconds=300,
            min_refresh_interval_seconds=5,
            page_size=10,
            timeout_seconds=5.0,
            guard=guard_err,
            http_client=hc,
        )
        err_res = await client_err.discover_series(available_reviews=[])
        assert err_res.status == "unavailable"
        assert "dummy-grid-secret-value" not in err_res.message
        assert "dummy-grid-secret-value" not in (
            guard_err.verification_snapshot().grid_last_error or ""
        )


@pytest.mark.anyio
async def test_grid_discovery_handles_401_and_429_cleanly(tmp_path: Path) -> None:
    async def auth_fail(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "invalid key"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(auth_fail)) as hc:
        guard = _make_guard(tmp_path)
        client = GridMatchDiscoveryClient(
            endpoint_url="https://api-op.grid.gg/central-data/graphql",
            api_key="bad-key",
            enabled=True,
            cache_ttl_seconds=300,
            page_size=10,
            timeout_seconds=5.0,
            guard=guard,
            http_client=hc,
        )
        res = await client.discover_series(available_reviews=[])
        assert res.status == "unavailable"
        assert res.series == []
        assert "bad-key" not in res.message
        assert guard.verification_snapshot().grid_state == "unavailable"

    async def rate_limited(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": "rate limit"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(rate_limited)) as hc:
        guard2 = _make_guard(tmp_path)
        client2 = GridMatchDiscoveryClient(
            endpoint_url="https://api-op.grid.gg/central-data/graphql",
            api_key="k",
            enabled=True,
            cache_ttl_seconds=300,
            page_size=10,
            timeout_seconds=5.0,
            guard=guard2,
            http_client=hc,
        )
        res2 = await client2.discover_series(available_reviews=[])
        assert res2.status == "rate_limited"
        assert guard2.verification_snapshot().grid_state == "rate_limited"


def test_grid_matches_endpoint_when_key_missing_never_breaks_startup(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.delenv("GRID_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app = create_app(
        AppSettings(
            explanation_cache_dir=tmp_path / "syn_cache",
            restricted_cache_dir=tmp_path / "res_cache",
            explanation_runtime_generation_enabled=False,
        )
    )
    with TestClient(app) as client:
        r = client.get("/api/v1/round-review/grid-matches")
        assert r.status_code == 200
        d = r.json()
        assert d["status"] == "not_configured"
        assert d["series"] == []

        status_res = client.get("/api/v1/integrations/status")
        assert status_res.status_code == 200
        s_json = status_res.json()
        assert s_json["gemini"]["verification_state"] == "not_configured"
        assert s_json["grid"]["verification_state"] == "not_configured"
        assert s_json["professional_data"]["loaded_map_count"] == 4


def test_grid_discovery_defaults_disabled_without_publication_permission(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("GRID_API_KEY", "test-dummy-grid-key")
    app = create_app(
        AppSettings(
            explanation_cache_dir=tmp_path / "syn_cache",
            restricted_cache_dir=tmp_path / "res_cache",
            explanation_runtime_generation_enabled=False,
        )
    )
    with TestClient(app) as client:
        assert app.state.replay_service.settings.grid_discovery_enabled is False
        r = client.get("/api/v1/round-review/grid-matches")
        assert r.status_code == 200
        assert r.json()["status"] == "not_configured"


def test_integrations_status_never_claims_verified_before_actual_request(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-dummy-gemini-key")
    monkeypatch.setenv("GRID_API_KEY", "test-dummy-grid-key")
    app = create_app(
        AppSettings(
            explanation_cache_dir=tmp_path / "syn_cache",
            restricted_cache_dir=tmp_path / "res_cache",
            explanation_runtime_generation_enabled=True,
            grid_discovery_enabled=True,
        )
    )
    with TestClient(app) as client:
        s = client.get("/api/v1/integrations/status").json()
        assert s["gemini"]["configured"] is True
        assert s["gemini"]["verification_state"] == "configured_untested"
        assert s["grid"]["configured"] is True
        assert s["grid"]["verification_state"] == "configured_untested"
        # Credentials are never echoed anywhere in status payload
        assert "test-dummy" not in str(s)
