"""Integration tests for chronological replay cursors, scores, missing timestamps, and spoiler gating."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import AppSettings
from app.main import create_app


def test_navigation_start_state_events_cursor_and_missing_timestamps(tmp_path: Path) -> None:
    settings = AppSettings(
        explanation_cache_dir=tmp_path / "syn_cache",
        restricted_cache_dir=tmp_path / "res_cache",
    )
    app = create_app(settings)
    with TestClient(app) as client:
        mid = "match:SYNTH_EXHIBITION_01"
        mp = "map:val:synth-exh-haven"

        # Round navigation reveals no winners or triggers
        nav = client.get(f"/api/v1/matches/{mid}/maps/{mp}/rounds")
        assert nav.status_code == 200
        nav_rounds = nav.json()["rounds"]
        assert len(nav_rounds) == 10
        assert "winner_team_id" not in nav_rounds[0]
        assert "primary_trigger" not in nav_rounds[0]

        # Round 2 start state shows continuous 1-0 starting score without Round 2 winner
        r2_start = client.get(f"/api/v1/matches/{mid}/maps/{mp}/rounds/2")
        assert r2_start.status_code == 200
        rs = r2_start.json()
        assert rs["score_before"] == {"team:TEAM_VGD": 1, "team:TEAM_CTD": 0}
        assert rs["clock_available"] is True
        assert rs["timing_mode"] == "RECORDED_TIMESTAMPS"
        assert "winner_team_id" not in rs

        # Chronological events cursor steps incrementally
        ev0 = client.get(f"/api/v1/matches/{mid}/maps/{mp}/rounds/2/events?cursor=2")
        assert ev0.status_code == 200
        e2 = ev0.json()
        assert e2["cursor_applied"] == 2
        assert e2["has_more"] is True
        assert len(e2["events"]) == 2
        seqs = [ev["sequence_index"] for ev in e2["events"]]
        assert seqs == sorted(seqs)

        default_events = client.get(f"/api/v1/matches/{mid}/maps/{mp}/rounds/2/events").json()
        assert default_events["cursor_applied"] == 0
        assert default_events["events"] == []
        assert client.get(f"/api/v1/matches/{mid}/maps/{mp}/rounds/2/analysis").json()["winner_team_id"] is None
        assert client.post(
            f"/api/v1/matches/{mid}/maps/{mp}/rounds/2/explanation", json={}
        ).json()["delivery_status"] == "UNAVAILABLE"

        # Out-of-bounds cursor returns clean 400 REPLAY_POSITION_INVALID
        bad_c = client.get(f"/api/v1/matches/{mid}/maps/{mp}/rounds/2/events?cursor=999")
        assert bad_c.status_code == 400
        assert bad_c.json()["error_code"] == "REPLAY_POSITION_INVALID"

        # Active playback analysis is withheld with NOT_YET_AVAILABLE; completed reveals facts
        active_an = client.get(
            f"/api/v1/matches/{mid}/maps/{mp}/rounds/2/analysis?playback_context=ROUND_ACTIVE"
        )
        assert active_an.status_code == 200
        assert active_an.json()["availability_status"] == "NOT_YET_AVAILABLE"
        assert active_an.json()["winner_team_id"] is None

        done_an = client.get(
            f"/api/v1/matches/{mid}/maps/{mp}/rounds/2/analysis?playback_context=ROUND_COMPLETE"
        )
        assert done_an.status_code == 200
        da = done_an.json()
        assert da["availability_status"] == "READY"
        assert da["round_classification"] == "UPSET"
        assert da["primary_trigger"] == "ECONOMY_UPSET"
        assert len(da["contextual_facts"]) >= 1

        # Round 9 has missing timestamps -> order-based simulation & null elapsed_seconds
        r9_default = client.get(f"/api/v1/matches/{mid}/maps/{mp}/rounds/9/events").json()
        r9_ev = client.get(f"/api/v1/matches/{mid}/maps/{mp}/rounds/9/events?cursor={r9_default['total_competitive_events']}")
        assert r9_ev.status_code == 200
        r9_data = r9_ev.json()
        assert r9_data["timing_mode"] == "ORDER_BASED_SIMULATION"
        assert len(r9_data["events"]) > 0
        assert all(e["elapsed_seconds"] is None for e in r9_data["events"])
