"""Integration tests for explanations, fresh-deploy hydration without GEMINI_API_KEY, and fallback."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.ai.cache_models import CachedExplanationRecord
from app.core.config import AppSettings
from app.main import create_app


def test_fresh_deployment_hydrates_artifacts_without_gemini_key_and_preserves_labels(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    fresh_cache = tmp_path / "empty_cache"
    settings = AppSettings(
        explanation_cache_dir=fresh_cache,
        restricted_cache_dir=tmp_path / "res_cache",
        explanation_runtime_generation_enabled=False,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        mid = "match:SYNTH_EXHIBITION_01"
        mp = "map:val:synth-exh-haven"

        # Round 1 is NORMAL -> SILENT_NORMAL_ROUND, zero prose, zero AI
        r1 = client.post(
            f"/api/v1/matches/{mid}/maps/{mp}/rounds/1/explanation",
            json={"playback_context": "ROUND_COMPLETE"},
        )
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["delivery_status"] == "SILENT_NORMAL_ROUND"
        assert d1["generation_source"] == "NONE"
        assert d1["headline"] is None

        # Active round suppresses insight even on upset round
        r3_act = client.post(
            f"/api/v1/matches/{mid}/maps/{mp}/rounds/3/explanation",
            json={"playback_context": "ROUND_ACTIVE"},
        )
        assert r3_act.status_code == 200
        assert r3_act.json()["delivery_status"] == "UNAVAILABLE"
        assert r3_act.json()["headline"] is None

        # Round 3 upset hydrated without GEMINI_API_KEY serves cached AI_NARRATIVE_PLAN faithfully
        r3 = client.post(
            f"/api/v1/matches/{mid}/maps/{mp}/rounds/3/explanation",
            json={"playback_context": "BUY_PHASE"},
        )
        assert r3.status_code == 200
        d3 = r3.json()
        assert d3["delivery_status"] == "READY"
        assert d3["generation_source"] == "AI_NARRATIVE_PLAN"
        assert d3["model_identifier"] == "gemini-2.5-flash"
        assert d3["cache_hit"] is True
        assert d3["headline"] and d3["explanation"]
        assert len(d3["supporting_fact_ids"]) >= 1

        # Also verify independent Phase 4A scenario via DEMO_JUMP
        r_eco = client.post(
            "/api/v1/matches/match:SYNTH_4A_ECO_UPSET/maps/map:val:synth-4a-eco/rounds/5/explanation",
            json={"playback_context": "DEMO_JUMP"},
        )
        assert r_eco.status_code == 200
        assert r_eco.json()["delivery_status"] == "READY"
        assert r_eco.json()["generation_source"] == "AI_NARRATIVE_PLAN"

        # Tampering with hydrated cache file falls back cleanly to DETERMINISTIC_SUMMARY (never AI)
        for cache_file in fresh_cache.glob("*.json"):
            rec = CachedExplanationRecord.model_validate_json(cache_file.read_text())
            if rec.round_id == "round:val:synth-exh-haven:R05":
                cache_file.write_text("{corrupt", encoding="utf-8")

        r5_fb = client.post(
            f"/api/v1/matches/{mid}/maps/{mp}/rounds/5/explanation",
            json={"playback_context": "ROUND_COMPLETE"},
        )
        assert r5_fb.status_code == 200
        d5 = r5_fb.json()
        assert d5["delivery_status"] == "READY"
        assert d5["generation_source"] == "DETERMINISTIC_SUMMARY"
        assert d5["model_identifier"] is None
