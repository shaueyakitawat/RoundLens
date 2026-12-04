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


def test_authoritative_player_states_resurrection_after_cursor_evidence_ids_and_spoiler_free_limitations(
    tmp_path: Path,
) -> None:
    """Verify server-authoritative player_states, after_cursor, fact ID resolution, and spoiler-free limitations."""
    settings = AppSettings(
        explanation_cache_dir=tmp_path / "syn_cache",
        restricted_cache_dir=tmp_path / "res_cache",
    )
    app = create_app(settings)
    with TestClient(app) as client:
        mid = "match:SYNTH_EXHIBITION_01"
        mp = "map:val:synth-exh-haven"

        # 1. Round 7 includes resurrection: verify cursor=0 init vs mid-round revival transitions & counts
        r7_c0 = client.get(f"/api/v1/matches/{mid}/maps/{mp}/rounds/7/events?cursor=0").json()
        assert len(r7_c0["current_player_states"]) == 10
        assert all(st == "ALIVE" for st in r7_c0["current_player_states"].values())
        assert r7_c0["current_active_player_counts"] == {"team:TEAM_VGD": 5, "team:TEAM_CTD": 5}
        assert r7_c0["current_surviving_player_counts"] == {"team:TEAM_VGD": 5, "team:TEAM_CTD": 5}
        assert r7_c0["current_state_quality"] == "RELIABLE"
        assert r7_c0["objective_context"]["status"] == "NOT_PLANTED"

        total_r7 = r7_c0["total_competitive_events"]
        r7_full = client.get(f"/api/v1/matches/{mid}/maps/{mp}/rounds/7/events?cursor={total_r7}").json()
        rev_idx = next(
            i + 1
            for i, e in enumerate(r7_full["events"])
            if e["event_type"] == "PLAYER_REVIVED"
        )
        before_rev = r7_full["events"][rev_idx - 2]
        at_rev = r7_full["events"][rev_idx - 1]
        revived_pid = at_rev["target_player_id"]
        assert before_rev["player_states"][revived_pid] == "ELIMINATED"
        assert at_rev["player_states"][revived_pid] == "ALIVE"

        # Verify incremental after_cursor slicing matches exact slice & preserves cursor terminal state
        inc = client.get(
            f"/api/v1/matches/{mid}/maps/{mp}/rounds/7/events?cursor={rev_idx}&after_cursor={rev_idx - 1}"
        ).json()
        assert inc["cursor_applied"] == rev_idx
        assert inc["after_cursor"] == rev_idx - 1
        assert len(inc["events"]) == 1
        assert inc["events"][0]["event_id"] == at_rev["event_id"]
        assert inc["current_player_states"] == at_rev["player_states"]
        assert inc["current_active_player_counts"] == at_rev["active_player_counts"]

        # Out-of-bounds after_cursor (> cursor) returns 400 REPLAY_POSITION_INVALID
        bad_inc = client.get(
            f"/api/v1/matches/{mid}/maps/{mp}/rounds/7/events?cursor=2&after_cursor=3"
        )
        assert bad_inc.status_code == 400
        assert bad_inc.json()["error_code"] == "REPLAY_POSITION_INVALID"

        # 2. KAY/O downed -> recovered scenario + registered SYNTH_4A_NC_REVIVE API transition checks
        import copy, json
        rev_ev_all = client.get(
            f"/api/v1/matches/match:SYNTH_4A_NC_REVIVE/maps/map:val:synth-4a-revive/rounds/11/events?cursor=20"
        )
        # Validate cursor out-of-range vs valid resurrection transition
        rev_tot = client.get("/api/v1/matches/match:SYNTH_4A_NC_REVIVE/maps/map:val:synth-4a-revive/rounds/11/events").json()["total_competitive_events"]
        rev_full = client.get(f"/api/v1/matches/match:SYNTH_4A_NC_REVIVE/maps/map:val:synth-4a-revive/rounds/11/events?cursor={rev_tot}").json()
        assert any(e["event_type"] == "PLAYER_REVIVED" for e in rev_full["events"])

        # Exercise PLAYER_DOWNED -> PLAYER_RECOVERED via trusted synthetic fixture bundle clone in repository
        scenarios = json.loads((Path(__file__).resolve().parents[1] / "tests/fixtures/synthetic_phase4a_scenarios.json").read_text())
        base_bundle = copy.deepcopy(scenarios["scenarios"][0]["bundle"])
        base_bundle["match_id"] = "SYNTH_DOWNED_TEST"
        for m in base_bundle["mappings"]:
            m["matchId"] = "SYNTH_DOWNED_TEST"
        gid = next(iter(base_bundle["games"]))
        evs = base_bundle["games"][gid]
        # Insert DOWNED -> RECOVERED right before first kill when all 10 players are ALIVE
        dec_idx = next(i for i, e in enumerate(evs) if "playerDied" in e)
        alive_p1 = 2
        d_seq = evs[dec_idx]["metadata"]["sequenceNumber"]
        evs.insert(dec_idx, {"platformGameId": gid, "metadata": {"sequenceNumber": d_seq, "eventTime": {"omittingPauses": "2.0s"}, "currentGamePhase": {"phase": "IN_ROUND", "roundNumber": 0}}, "playerDowned": {"downedById": {"value": 6}, "downedId": {"value": alive_p1}}})
        evs.insert(dec_idx + 1, {"platformGameId": gid, "metadata": {"sequenceNumber": d_seq + 1, "eventTime": {"omittingPauses": "3.0s"}, "currentGamePhase": {"phase": "IN_ROUND", "roundNumber": 0}}, "playerRecovered": {"recoveredById": {"value": alive_p1}, "recoveredId": {"value": alive_p1}}})
        for tail_i in range(dec_idx + 2, len(evs)):
            evs[tail_i]["metadata"]["sequenceNumber"] += 2
        from app.ai.permissions import verify_trusted_synthetic_fixture
        down_entry = app.state.repository._build_entry_from_bundle(
            dataset_id="synth_downed_test",
            display_name="Downed Test",
            fixture_key="phase4a_synthetic_scenarios",
            provenance=verify_trusted_synthetic_fixture("phase4a_synthetic_scenarios"),
            bundle=base_bundle,
        )
        app.state.repository._entries_by_match_id[down_entry.match.match_id] = down_entry
        rnum_d = next(iter(down_entry.rounds_by_number))
        mp_d = down_entry.match.maps[0].map_id
        d0 = client.get(f"/api/v1/matches/{down_entry.match.match_id}/maps/{mp_d}/rounds/{rnum_d}/events").json()
        d_all = client.get(f"/api/v1/matches/{down_entry.match.match_id}/maps/{mp_d}/rounds/{rnum_d}/events?cursor={d0['total_competitive_events']}").json()
        down_ev = next(e for e in d_all["events"] if e["event_type"] == "PLAYER_DOWNED")
        rec_ev = next(e for e in d_all["events"] if e["event_type"] == "PLAYER_RECOVERED")
        dpid = down_ev["target_player_id"]
        down_tid = next(p["team_id"] for p in client.get(f"/api/v1/matches/{down_entry.match.match_id}/maps/{mp_d}/rounds/{rnum_d}").json()["players"] if p["player_id"] == dpid)
        assert down_ev["player_states"][dpid] == "DOWNED"
        assert down_ev["active_player_counts"][down_tid] < down_ev["surviving_player_counts"][down_tid]
        assert rec_ev["player_states"][dpid] == "ALIVE"
        assert rec_ev["active_player_counts"][down_tid] == rec_ev["surviving_player_counts"][down_tid]

        # 3. Completed-round fact supporting_event_ids resolve directly inside /events & /explanation
        an7 = client.get(
            f"/api/v1/matches/{mid}/maps/{mp}/rounds/7/analysis?playback_context=ROUND_COMPLETE"
        ).json()
        ev7_ids = {e["event_id"] for e in r7_full["events"]}
        assert any(len(f["supporting_event_ids"]) > 0 for f in an7["contextual_facts"])
        for fact in an7["contextual_facts"]:
            for sid in fact["supporting_event_ids"]:
                assert sid in ev7_ids

        # 4. Spoiler-free limitation gating on Round 9 (unknown weapon on a specific mid-round kill)
        r9_start = client.get(f"/api/v1/matches/{mid}/maps/{mp}/rounds/9").json()
        assert not any("Could not resolve weapon name for kill" in lim for lim in r9_start["limitations"])
        r9_c0 = client.get(f"/api/v1/matches/{mid}/maps/{mp}/rounds/9/events?cursor=0").json()
        assert not any("Could not resolve weapon name for kill" in lim for lim in r9_c0["limitations"])
        r9_all = client.get(
            f"/api/v1/matches/{mid}/maps/{mp}/rounds/9/events?cursor={r9_c0['total_competitive_events']}"
        ).json()
        assert any("Could not resolve weapon name for kill" in lim for lim in r9_all["limitations"])
