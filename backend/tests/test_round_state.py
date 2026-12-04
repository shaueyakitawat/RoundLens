"""Unit and local real-match integration tests for deterministic round-state reconstruction."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.engine.round_state import reconstruct_round_state
from app.ingestion.vct_hackathon import load_gzip_json
from app.normalization.validator import cross_validate_match_states
from app.normalization.vct_hackathon import VctHackathonNormalizer
from app.schemas.state import SpikeObjectiveState, StateQuality

FIXTURES_DIR = Path(__file__).parent / "fixtures"
RAW_VCT_DIR = Path(__file__).resolve().parents[2] / "data" / "raw" / "vcthackathon"


def test_synthetic_round_state_revive_and_post_decision_exclusion() -> None:
    bundle = json.loads((FIXTURES_DIR / "synthetic_match_bundle.json").read_text(encoding="utf-8"))
    match, _ = VctHackathonNormalizer().normalize(
        match_id=bundle["match_id"],
        tournaments=bundle["tournaments"],
        teams=bundle["teams"],
        players=bundle["players"],
        mappings=bundle["mappings"],
        raw_games_by_platform_id=bundle["games"],
    )
    cmap = match.maps[0]
    rnd = cmap.rounds[0]
    rstate = reconstruct_round_state(
        rnd,
        player_teams={p.player_id: p.team_id for p in cmap.players},
        team_a_id=match.teams[0].team_id,
        team_b_id=match.teams[1].team_id,
    )
    assert rstate.overall_state_quality == StateQuality.RELIABLE
    assert rstate.objective_state.status == SpikeObjectiveState.DETONATED
    # Post-decision spike self-kill (seq 20) and ROUND_END (seq 21) must be excluded.
    assert len(rstate.excluded_post_decision_event_ids) == 2
    assert any(i.issue_code == "POST_DECISION_EVENT" for i in rstate.data_quality_issues)

    # Final competitive state must reflect revived player P1 alive (5v5) and round_decided=True.
    final = rstate.final_competitive_state()
    assert final.round_decided is True
    assert final.team_a_surviving_count == 5
    assert final.team_b_surviving_count == 5
    assert rstate.state_before(final.event_id) is not None
    assert rstate.state_after(final.event_id) == final
    assert len(rstate.complete_timeline()) == len(rstate.snapshots) + 1
    assert rstate.uncertainty_intervals() == []


def test_largest_verified_advantage_and_uncertainty_intervals() -> None:
    bundle = json.loads((FIXTURES_DIR / "synthetic_match_bundle.json").read_text(encoding="utf-8"))
    # Inject a duplicate kill in synthetic bundle before roundDecided to test uncertainty_intervals().
    events = list(bundle["games"]["val:synth-game-1"])
    dup_kill = {
        "platformGameId": "val:synth-game-1",
        "metadata": {"sequenceNumber": 17, "eventTime": {"omittingPauses": "146.000s"}, "currentGamePhase": {"phase": "IN_ROUND", "roundNumber": 0}},
        "playerDied": {"killerId": {"value": 6}, "deceasedId": {"value": 1}},
    }
    # Replace seq 17 (revive) with a second kill on player 1 (who died at seq 15) -> DUPLICATE_KILL
    events = [dup_kill if e["metadata"]["sequenceNumber"] == 17 else e for e in events]
    bundle["games"]["val:synth-game-1"] = events

    match, _ = VctHackathonNormalizer().normalize(
        match_id=bundle["match_id"],
        tournaments=bundle["tournaments"],
        teams=bundle["teams"],
        players=bundle["players"],
        mappings=bundle["mappings"],
        raw_games_by_platform_id=bundle["games"],
    )
    cmap = match.maps[0]
    rstate = reconstruct_round_state(
        cmap.rounds[0],
        player_teams={p.player_id: p.team_id for p in cmap.players},
        team_a_id=match.teams[0].team_id,
        team_b_id=match.teams[1].team_id,
    )
    assert rstate.overall_state_quality == StateQuality.UNCERTAIN
    intervals = rstate.uncertainty_intervals()
    assert len(intervals) == 1
    assert "DUPLICATE_KILL" in intervals[0].reasons
    # Team B held a 5v4 advantage at seq 15 before the duplicate kill occurred.
    peak = rstate.largest_verified_advantage(match.teams[1].team_id)
    assert peak is not None and peak.advantage == 1


@pytest.mark.skipif(
    not (RAW_VCT_DIR / "val:59c3d764-d19a-40c9-b370-80671139b498.json.gz").exists(),
    reason="Private raw VCT match files not present locally",
)
def test_real_vct_match_112138727088677911_integration() -> None:
    """Local-only integration validation against real VCT EMEA Stage 1 2024 match 112138727088677911."""
    tournaments = load_gzip_json(RAW_VCT_DIR / "tournaments.json.gz")
    teams = load_gzip_json(RAW_VCT_DIR / "teams.json.gz")
    players = load_gzip_json(RAW_VCT_DIR / "players.json.gz")
    mappings = load_gzip_json(RAW_VCT_DIR / "mapping_data_v2.json.gz")
    icebox_id = "val:59c3d764-d19a-40c9-b370-80671139b498"
    breeze_id = "val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa"
    raw_games = {
        icebox_id: load_gzip_json(RAW_VCT_DIR / f"{icebox_id}.json.gz"),
        breeze_id: load_gzip_json(RAW_VCT_DIR / f"{breeze_id}.json.gz"),
    }

    match, pid_maps = VctHackathonNormalizer().normalize(
        match_id="112138727088677911",
        tournaments=tournaments,
        teams=teams,
        players=players,
        mappings=mappings,
        raw_games_by_platform_id=raw_games,
    )
    assert len(match.maps) == 2
    assert sum(len(m.rounds) for m in match.maps) == 48

    round_states_by_id = {}
    for cmap in match.maps:
        pt = {p.player_id: p.team_id for p in cmap.players}
        for rnd in cmap.rounds:
            rs = reconstruct_round_state(
                rnd,
                player_teams=pt,
                team_a_id=match.teams[0].team_id,
                team_b_id=match.teams[1].team_id,
            )
            round_states_by_id[rnd.round_id] = rs
            assert rs.overall_state_quality == StateQuality.RELIABLE

    cv = cross_validate_match_states(
        match,
        round_states_by_id,
        raw_games_by_map_id={m.map_id: raw_games[m.source_identifier] for m in match.maps},
        source_player_id_maps=pid_maps,
    )
    assert cv.independent_snapshot_verified_rounds == 48
    assert cv.snapshot_checks > 48
    assert cv.turning_point_checks > 0
    assert cv.resurrection_interval_checks > 0
    assert cv.reconstruction_only_rounds == 0
    assert cv.snapshot_mismatches == 0
    assert cv.score_mismatches == 0


def test_intermediate_snapshot_mismatch_downgrades_round_capability() -> None:
    """Genuine intermediate raw snapshot disagreement must degrade alive capability cleanly."""
    from app.schemas.capabilities import CapabilityStatus, DataCapability, SourceProvenance
    from app.schemas.events import CanonicalEventType, Event, EventCategory
    from app.schemas.match import Map, Match, Player, Team
    from app.schemas.round import Round

    players = [
        Player(player_id="a1", source_identifier="p1", team_id="team_a", display_name="A1"),
        Player(player_id="b1", source_identifier="p2", team_id="team_b", display_name="B1"),
    ]
    rnd = Round(
        round_id="r:mismatch",
        round_number=1,
        map_id="m:1",
        attacking_team_id="team_a",
        defending_team_id="team_b",
        winner_team_id="team_a",
        ending_reason="ELIMINATE",
        capabilities=DataCapability(
            ordered_kills=CapabilityStatus.VERIFIED,
            reliable_alive_states=CapabilityStatus.VERIFIED,
            verified_round_outcomes=CapabilityStatus.VERIFIED,
        ),
        events=[
            Event(
                event_id="ev1",
                round_id="r:mismatch",
                sequence_index=0,
                source_sequence_number=15,
                event_type=CanonicalEventType.KILL,
                event_category=EventCategory.COMPETITIVE,
                source_event_type="playerDied",
                source_reference="seq:15",
                actor_player_id="a1",
                target_player_id="b1",
                actor_team_id="team_a",
            ),
            Event(
                event_id="ev2",
                round_id="r:mismatch",
                sequence_index=1,
                source_sequence_number=18,
                event_type=CanonicalEventType.ROUND_DECIDED,
                event_category=EventCategory.COMPETITIVE,
                source_event_type="roundDecided",
                source_reference="seq:18",
            ),
        ],
    )
    match = Match(
        match_id="m:mismatch",
        source_provider="synthetic_test",
        source_url="synthetic",
        dataset_hash="0" * 64,
        schema_version="2.0.0",
        provenance=SourceProvenance(
            source_provider="synthetic_test",
            source_url="synthetic",
            dataset_hash="0" * 64,
            schema_version="2.0.0",
        ),
        teams=[
            Team(team_id="team_a", source_identifier="t_a", name="A"),
            Team(team_id="team_b", source_identifier="t_b", name="B"),
        ],
        maps=[Map(map_id="m:1", map_name="Ascent", source_identifier="val:mm", players=players, rounds=[rnd])],
    )
    rs = reconstruct_round_state(
        rnd,
        player_teams={"a1": "team_a", "b1": "team_b"},
        team_a_id="team_a",
        team_b_id="team_b",
    )
    raw = [
        {"roundStarted": {"roundNumber": 1}, "metadata": {"sequenceNumber": 10}},
        # At seq 16 (after b1 supposedly died at seq 15), raw snapshot still shows b1 alive (health 100)!
        {
            "snapshot": {
                "players": [
                    {"playerId": {"value": 1}, "aliveState": {"health": 100}},
                    {"playerId": {"value": 2}, "aliveState": {"health": 100}},
                ]
            },
            "metadata": {"sequenceNumber": 16},
        },
        {"roundEnded": {"roundNumber": 1}, "metadata": {"sequenceNumber": 20}},
    ]
    cv = cross_validate_match_states(
        match,
        {rnd.round_id: rs},
        raw_games_by_map_id={"m:1": raw},
        source_player_id_maps={"m:1": {1: "a1", 2: "b1"}},
    )
    assert cv.snapshot_mismatches == 1
    assert rnd.capabilities.reliable_alive_states == CapabilityStatus.UNRELIABLE
    assert rs.overall_state_quality == StateQuality.UNCERTAIN


def test_partial_snapshots_mixed_mismatch_unknown_arithmetic_and_score_mismatch() -> None:
    """Partial/ambiguous snapshots never infer kills, mixed mismatches block verification, and score mismatch propagates."""
    from app.schemas.capabilities import CapabilityStatus, DataCapability, SourceProvenance
    from app.schemas.events import CanonicalEventType, Event, EventCategory
    from app.schemas.match import Map, Match, Player, Team
    from app.schemas.round import Round

    players = [
        Player(player_id="a1", source_identifier="p1", team_id="team_a", display_name="A1"),
        Player(player_id="b1", source_identifier="p2", team_id="team_b", display_name="B1"),
    ]
    rnd1 = Round(
        round_id="r:partial",
        round_number=1,
        map_id="m:1",
        attacking_team_id="team_a",
        defending_team_id="team_b",
        winner_team_id="team_a",
        score_before={"team_a": 0, "team_b": 0},
        score_after={"team_a": 1, "team_b": 0},
        ending_reason="ELIMINATE",
        capabilities=DataCapability(
            ordered_kills=CapabilityStatus.VERIFIED,
            reliable_alive_states=CapabilityStatus.VERIFIED,
            verified_round_outcomes=CapabilityStatus.VERIFIED,
        ),
        events=[
            Event(
                event_id="ev0",
                round_id="r:partial",
                sequence_index=0,
                source_sequence_number=11,
                event_type=CanonicalEventType.SPIKE_PLANT_STARTED,
                event_category=EventCategory.COMPETITIVE,
                source_event_type="spikePlantStarted",
                source_reference="seq:11",
                actor_player_id="a1",
                actor_team_id="team_a",
            ),
            Event(
                event_id="ev1",
                round_id="r:partial",
                sequence_index=1,
                source_sequence_number=15,
                event_type=CanonicalEventType.KILL,
                event_category=EventCategory.COMPETITIVE,
                source_event_type="playerDied",
                source_reference="seq:15",
                actor_player_id="a1",
                target_player_id="b1",
                actor_team_id="team_a",
            ),
            Event(
                event_id="ev2",
                round_id="r:partial",
                sequence_index=2,
                source_sequence_number=20,
                event_type=CanonicalEventType.ROUND_DECIDED,
                event_category=EventCategory.COMPETITIVE,
                source_event_type="roundDecided",
                source_reference="seq:20",
            ),
        ],
    )
    # Round 2 has intentionally inconsistent starting score (expects 1-0, has 5-0) -> score_mismatches > 0
    rnd2 = Round(
        round_id="r:scorebad",
        round_number=2,
        map_id="m:1",
        attacking_team_id="team_b",
        defending_team_id="team_a",
        winner_team_id="team_a",
        score_before={"team_a": 5, "team_b": 0},
        score_after={"team_a": 6, "team_b": 0},
        ending_reason="ELIMINATE",
        capabilities=DataCapability(
            ordered_kills=CapabilityStatus.VERIFIED,
            reliable_alive_states=CapabilityStatus.VERIFIED,
            verified_round_outcomes=CapabilityStatus.VERIFIED,
        ),
        events=[
            Event(
                event_id="ev21",
                round_id="r:scorebad",
                sequence_index=0,
                source_sequence_number=35,
                event_type=CanonicalEventType.ROUND_DECIDED,
                event_category=EventCategory.COMPETITIVE,
                source_event_type="roundDecided",
                source_reference="seq:35",
            ),
        ],
    )
    match = Match(
        match_id="m:val",
        source_provider="synthetic_test",
        source_url="synthetic",
        dataset_hash="0" * 64,
        schema_version="2.0.0",
        provenance=SourceProvenance(
            source_provider="synthetic_test",
            source_url="synthetic",
            dataset_hash="0" * 64,
            schema_version="2.0.0",
        ),
        teams=[
            Team(team_id="team_a", source_identifier="t_a", name="A"),
            Team(team_id="team_b", source_identifier="t_b", name="B"),
        ],
        maps=[
            Map(
                map_id="m:1",
                map_name="Ascent",
                source_identifier="val:val",
                final_score={"team_a": 6, "team_b": 0},
                players=players,
                rounds=[rnd1, rnd2],
            )
        ],
    )
    rs1 = reconstruct_round_state(rnd1, player_teams={"a1": "team_a", "b1": "team_b"}, team_a_id="team_a", team_b_id="team_b")
    rs2 = reconstruct_round_state(rnd2, player_teams={"a1": "team_a", "b1": "team_b"}, team_a_id="team_a", team_b_id="team_b")

    # Test None-safe arithmetic when an event references an unknown player
    rnd_unk = rnd1.model_copy(
        update={
            "events": [
                Event(
                    event_id="ev_unk",
                    round_id="r:partial",
                    sequence_index=0,
                    source_sequence_number=12,
                    event_type=CanonicalEventType.KILL,
                    event_category=EventCategory.COMPETITIVE,
                    source_event_type="playerDied",
                    source_reference="seq:12",
                    actor_player_id="a1",
                    target_player_id="ghost_unknown",
                    actor_team_id="team_a",
                )
            ]
        }
    )
    rs_unk = reconstruct_round_state(rnd_unk, player_teams={"a1": "team_a", "b1": "team_b"}, team_a_id="team_a", team_b_id="team_b")
    assert rs_unk.overall_state_quality == StateQuality.UNCERTAIN
    # Force an uncertain None count into cross_validate_match_states -> safely counts unavailable without TypeError
    snap_none = rs_unk.snapshots[-1].model_copy(update={"team_b_surviving_count": None})
    rs_none = rs_unk.model_copy(update={"snapshots": [snap_none]})
    cv_none = cross_validate_match_states(
        match,
        {rnd1.round_id: rs_none, rnd2.round_id: rs2},
        raw_games_by_map_id={
            "m:1": [
                {"roundStarted": {"roundNumber": 1}, "metadata": {"sequenceNumber": 10}},
                {"snapshot": {"players": [{"playerId": {"value": 1}, "aliveState": {"health": 100}}, {"playerId": {"value": 2}, "aliveState": {"health": 100}}]}, "metadata": {"sequenceNumber": 15}},
                {"roundEnded": {"roundNumber": 1}, "metadata": {"sequenceNumber": 25}},
            ]
        },
        source_player_id_maps={"m:1": {1: "a1", 2: "b1"}},
    )
    assert cv_none.snapshot_checks == 0

    raw = [
        {"roundStarted": {"roundNumber": 1}, "metadata": {"sequenceNumber": 10}},
        # Partial snapshot omitting p2 record -> must count unavailable_snapshots, NEVER mismatch
        {"snapshot": {"players": [{"playerId": {"value": 1}, "aliveState": {"health": 100}}]}, "metadata": {"sequenceNumber": 12}},
        # Matching snapshot before kill (1v1 -> checks=1)
        {"snapshot": {"players": [{"playerId": {"value": 1}, "aliveState": {"health": 100}}, {"playerId": {"value": 2}, "aliveState": {"health": 100}}]}, "metadata": {"sequenceNumber": 13}},
        # Mismatching snapshot after kill (shows p2 alive health 100 when p2 died at seq 15!)
        {"snapshot": {"players": [{"playerId": {"value": 1}, "aliveState": {"health": 100}}, {"playerId": {"value": 2}, "aliveState": {"health": 100}}]}, "metadata": {"sequenceNumber": 16}},
        {"roundEnded": {"roundNumber": 1}, "metadata": {"sequenceNumber": 25}},
        {"roundStarted": {"roundNumber": 2}, "metadata": {"sequenceNumber": 30}},
        {"roundEnded": {"roundNumber": 2}, "metadata": {"sequenceNumber": 40}},
    ]
    cv = cross_validate_match_states(
        match,
        {rnd1.round_id: rs1, rnd2.round_id: rs2},
        raw_games_by_map_id={"m:1": raw},
        source_player_id_maps={"m:1": {1: "a1", 2: "b1"}},
    )
    assert cv.unavailable_snapshots >= 1
    assert cv.snapshot_matches >= 1
    assert cv.snapshot_mismatches == 1
    # Mixed match+mismatch must NOT count round 1 as independent_snapshot_verified_rounds
    assert cv.independent_snapshot_verified_rounds == 0
    assert cv.score_mismatches >= 1
    assert rnd2.capabilities.verified_round_outcomes == CapabilityStatus.UNRELIABLE
