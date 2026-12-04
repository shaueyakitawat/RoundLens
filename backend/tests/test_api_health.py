"""Integration tests for FastAPI /health, /demo, /evaluation, and OpenAPI schema generation."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import AppSettings
from app.main import create_app


def _make_settings(tmp_path: Path) -> AppSettings:
    return AppSettings(
        explanation_cache_dir=tmp_path / "syn_cache",
        restricted_cache_dir=tmp_path / "res_cache",
        explanation_runtime_generation_enabled=False,
    )


def test_health_readiness_openapi_and_headers(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path))
    with TestClient(app) as client:
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["service_name"] == "roundlens-api"
        assert data["api_version"] == "1.0.0"
        assert data["status"] == "ok"
        assert data["repository_ready"] is True
        assert data["permitted_dataset_count"] == 9  # 1 coherent exhibition + 8 independent scenarios
        assert data["runtime_generation_enabled"] is False
        assert "X-Request-Id" in resp.headers

        openapi = client.get("/openapi.json")
        assert openapi.status_code == 200
        paths = openapi.json()["paths"]
        assert "/health" in paths
        assert "/api/v1/matches" in paths
        assert "/api/v1/demo" in paths
        assert "/api/v1/evaluation" in paths

        docs = client.get("/docs")
        assert docs.status_code == 200


def test_demo_and_truthful_evaluation_endpoints(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path))
    with TestClient(app) as client:
        demo = client.get("/api/v1/demo")
        assert demo.status_code == 200
        d = demo.json()
        assert d["is_synthetic"] is True
        assert d["source_label"] == "SYNTHETIC REPLAY — DEMONSTRATION DATA"
        assert d["default_match_id"] == "match:SYNTH_EXHIBITION_01"
        assert d["buy_phase_window_seconds"] == 30
        assert len(d["showcase_scenarios"]) >= 5

        eval_resp = client.get("/api/v1/evaluation")
        assert eval_resp.status_code == 200
        ev = eval_resp.json()
        assert "BLOCKED_BY_PERMISSION" in ev["professional_data_permission_status"]
        dims = {item["dimension_id"]: item for item in ev["dimensions"]}
        assert dims["held_out_detector_evaluation"]["status"] == "SYNTHETIC_ENGINEERING_EVALUATION"
        assert dims["held_out_detector_evaluation"]["metrics"]["precision"] == 1.0
        assert dims["held_out_detector_evaluation"]["metrics"]["human_review"] == "NOT_REVIEWED"
        assert dims["independent_claim_accuracy"]["status"] == "AGENT_ASSISTED_CLAIM_AUDIT"
        assert dims["independent_claim_accuracy"]["metrics"]["total_atomic_claims"] == 45
        assert dims["independent_claim_accuracy"]["metrics"]["grounded_claim_rate"] == 1.0
        assert dims["independent_claim_accuracy"]["metrics"]["semantic_support_rate"] == 1.0
        assert dims["secondary_fan_research"]["status"] == "COMPLETED"
        assert dims["secondary_fan_research"]["metrics"]["product_tested"] is False
        assert dims["secondary_fan_research"]["metrics"]["human_participant_count"] == 0
        assert dims["fan_comprehension_study"]["status"] == "NOT_CONDUCTED"
        assert dims["fan_comprehension_study"]["metrics"]["human_participant_count"] == 0
