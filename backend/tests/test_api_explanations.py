"""Integration tests for explanations, fresh-deploy hydration without GEMINI_API_KEY, and fallback."""

from __future__ import annotations

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Event
import pytest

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
        assert app.state.repository.hydration_stats == {"imported": 11, "skipped_existing": 0, "rejected": 0}
        assert len(app.state.repository.permitted_datasets) == 9
        assert app.state.replay_service._explanation_service.provider is None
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

        outcome_only = client.post(
            "/api/v1/matches/match:SYNTH_4A_NC_OUTCOME_ONLY/maps/map:val:synth-4a-outcome-only/rounds/6/explanation",
            json={"playback_context": "ROUND_COMPLETE"},
        )
        assert outcome_only.json()["delivery_status"] == "ABSTAINED"
        assert outcome_only.json()["explanation"] is None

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

        # A valid-looking cache record with changed prose must not be served as AI.
        for cache_file in fresh_cache.glob("*.json"):
            rec = CachedExplanationRecord.model_validate_json(cache_file.read_text())
            if rec.round_id == "round:val:synth-exh-haven:R03":
                rec.response.explanation = "A false but syntactically valid explanation."
                cache_file.write_text(rec.model_dump_json(), encoding="utf-8")
        tampered = client.post(
            f"/api/v1/matches/{mid}/maps/{mp}/rounds/3/explanation",
            json={"playback_context": "BUY_PHASE"},
        )
        assert tampered.json()["generation_source"] == "DETERMINISTIC_SUMMARY"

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


def test_timeout_includes_queue_and_holds_slot_until_worker_finishes(tmp_path, monkeypatch):
    settings = AppSettings(
        deployable_artifacts_dir=tmp_path / "no_artifacts",
        explanation_cache_dir=tmp_path / "syn_cache",
        restricted_cache_dir=tmp_path / "res_cache",
        api_request_timeout_seconds=1,
        api_max_concurrent_generations=1,
    )
    app = create_app(settings)
    started, release = Event(), Event()
    calls = []
    url = "/api/v1/matches/match:SYNTH_EXHIBITION_01/maps/map:val:synth-exh-haven/rounds/3/explanation"
    with TestClient(app) as client:
        service = app.state.replay_service._explanation_service
        original = service.generate_round_explanation

        def blocked_generation(**kwargs):
            calls.append(1)
            started.set()
            if not release.wait(10):
                raise RuntimeError("test worker was not released")
            return original(**kwargs)

        monkeypatch.setattr(service, "generate_round_explanation", blocked_generation)
        try:
            with ThreadPoolExecutor(max_workers=1) as executor:
                first = executor.submit(client.post, url, json={"playback_context": "BUY_PHASE"})
                assert started.wait(3)
                assert first.result(timeout=3).json()["delivery_status"] == "UNAVAILABLE"
                second = client.post(url, json={"playback_context": "BUY_PHASE"})
                assert second.json()["delivery_status"] == "UNAVAILABLE"
                assert len(calls) == 1
        finally:
            release.set()


def test_explanation_rate_limit_applies_to_uncached_generation_only(tmp_path):
    # Uncached eligible generation obeys strict api_rate_limit=1
    app_uncached = create_app(AppSettings(
        deployable_artifacts_dir=tmp_path / "no_artifacts",
        explanation_cache_dir=tmp_path / "syn_cache_uncached",
        restricted_cache_dir=tmp_path / "res_cache_uncached",
        api_rate_limit=1,
    ))
    url = "/api/v1/matches/match:SYNTH_EXHIBITION_01/maps/map:val:synth-exh-haven/rounds/3/explanation"
    with TestClient(app_uncached) as client:
        assert client.post(url, json={"playback_context": "BUY_PHASE"}).status_code == 200
        response = client.post(url, json={"playback_context": "BUY_PHASE"})
        assert response.status_code == 429
        assert response.json()["error_code"] == "RATE_LIMITED"

    # Validated cache hits NEVER trigger false 429s or semaphore starvation under concurrency
    app_cached = create_app(AppSettings(
        explanation_cache_dir=tmp_path / "syn_cache_cached",
        restricted_cache_dir=tmp_path / "res_cache_cached",
        api_rate_limit=1,
        api_max_concurrent_generations=1,
    ))
    with TestClient(app_cached) as client:
        with ThreadPoolExecutor(max_workers=8) as executor:
            futs = [
                executor.submit(client.post, url, json={"playback_context": "BUY_PHASE"})
                for _ in range(16)
            ]
            results = [f.result(timeout=5) for f in futs]
        assert all(r.status_code == 200 for r in results)
        assert all(r.json()["cache_hit"] is True for r in results)
        assert all(r.json()["generation_source"] == "AI_NARRATIVE_PLAN" for r in results)


@pytest.mark.parametrize("tamper", ["prose", "missing_plan", "cache_key"])
def test_fresh_cache_rejects_altered_artifact_even_with_updated_manifest(tmp_path, monkeypatch, tamper):
    import hashlib
    import json
    import shutil

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    artifact_dir = tmp_path / "artifacts"
    source = Path(__file__).resolve().parents[2] / "data/demo/precomputed_explanations"
    shutil.copytree(source, artifact_dir)
    manifest_path = artifact_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    entry = next(e for e in manifest["entries"] if e["round_id"] == "round:val:synth-exh-haven:R03")
    artifact = artifact_dir / entry["filename"]
    record = json.loads(artifact.read_text())
    if tamper == "prose":
        record["response"]["explanation"] = "A false but syntactically valid explanation."
    elif tamper == "missing_plan":
        record["narrative_plan"] = None
    else:
        record["cache_key"] = "a" * 64
        entry["cache_key"] = "a" * 64
    artifact.write_text(json.dumps(record))
    entry["file_sha256"] = hashlib.sha256(artifact.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest))
    app = create_app(AppSettings(
        deployable_artifacts_dir=artifact_dir,
        explanation_cache_dir=tmp_path / "cache",
        restricted_cache_dir=tmp_path / "restricted",
        explanation_runtime_generation_enabled=False,
    ))
    with TestClient(app) as client:
        assert app.state.repository.hydration_stats == {"imported": 10, "skipped_existing": 0, "rejected": 1}
        assert app.state.replay_service._explanation_service.provider is None
        response = client.post(
            "/api/v1/matches/match:SYNTH_EXHIBITION_01/maps/map:val:synth-exh-haven/rounds/3/explanation",
            json={"playback_context": "BUY_PHASE"},
        )
        assert response.json()["generation_source"] == "DETERMINISTIC_SUMMARY"
