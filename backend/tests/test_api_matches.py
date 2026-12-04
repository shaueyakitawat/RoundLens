"""Integration tests for /api/v1/matches catalogue, details, and error sanitization."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.core.config import AppSettings
from app.main import create_app


def test_match_catalogue_and_detail_omit_final_scores_and_future_outcomes(tmp_path: Path) -> None:
    settings = AppSettings(
        explanation_cache_dir=tmp_path / "syn_cache",
        restricted_cache_dir=tmp_path / "res_cache",
        explanation_runtime_generation_enabled=False,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        catalogue = client.get("/api/v1/matches")
        assert catalogue.status_code == 200
        matches = catalogue.json()
        assert len(matches) == 9
        exh = next(m for m in matches if m["match_id"] == "match:SYNTH_EXHIBITION_01")
        assert exh["source_label"] == "SYNTHETIC REPLAY — DEMONSTRATION DATA"
        assert exh["is_synthetic"] is True
        assert exh["public_display_permitted"] is True
        assert exh["maps"][0]["round_count"] == 10
        # No restricted match ID may ever appear in catalogue
        assert all("112138727088677911" not in m["match_id"] for m in matches)

        detail = client.get("/api/v1/matches/match:SYNTH_EXHIBITION_01")
        assert detail.status_code == 200
        body = detail.json()
        assert len(body["roster"]) == 10
        assert "final_score" not in body["maps"][0]
        assert "events" not in body

        # Unknown match / map / round produce structured sanitized errors
        u_match = client.get("/api/v1/matches/does_not_exist")
        assert u_match.status_code == 404
        assert u_match.json()["error_code"] == "UNKNOWN_MATCH"

        u_map = client.get("/api/v1/matches/match:SYNTH_EXHIBITION_01/maps/bad_map/rounds")
        assert u_map.status_code == 404
        assert u_map.json()["error_code"] == "UNKNOWN_MAP"

        u_round = client.get("/api/v1/matches/match:SYNTH_EXHIBITION_01/maps/map:val:synth-exh-haven/rounds/99")
        assert u_round.status_code == 404
        assert u_round.json()["error_code"] == "UNKNOWN_ROUND"


def test_repository_rejects_multimap_bundle(tmp_path, monkeypatch):
    from app.normalization.vct_hackathon import VctHackathonNormalizer

    normalize = VctHackathonNormalizer.normalize

    def duplicate_map(self, **kwargs):
        match, report = normalize(self, **kwargs)
        match.maps.append(match.maps[0].model_copy(deep=True))
        return match, report

    monkeypatch.setattr(VctHackathonNormalizer, "normalize", duplicate_map)
    app = create_app(AppSettings(
        explanation_cache_dir=tmp_path / "syn_cache", restricted_cache_dir=tmp_path / "res_cache"
    ))
    with pytest.raises(ValueError, match="exactly one map"):
        with TestClient(app):
            pass
