"""Unit tests for deterministic contextual intelligence and typed fact derivation."""

from __future__ import annotations

from app.engine.contextual_facts import extract_contextual_facts
from app.engine.round_state import reconstruct_round_state
from app.engine.upset_detector import evaluate_round_triggers
from app.schemas.capabilities import CapabilityStatus, DataCapability
from app.schemas.equipment import PlayerLoadout, TeamEquipment
from app.schemas.events import CanonicalEventType, Event, EventCategory
from app.schemas.round import Round

PLAYER_TEAMS = {f"a{i}": "team_a" for i in range(1, 6)} | {f"b{i}": "team_b" for i in range(1, 6)}


def _ev(
    idx: int,
    etype: CanonicalEventType,
    *,
    actor: str | None = None,
    target: str | None = None,
    elapsed: float | None = 10.0,
    weapon: str | None = "Vandal",
    weapon_id: str | None = "W_VANDAL",
    category: EventCategory = EventCategory.COMPETITIVE,
    cause: str | None = None,
) -> Event:
    return Event(
        event_id=f"ev:ctx:{idx}",
        round_id="r:ctx:1",
        sequence_index=idx,
        event_type=etype,
        event_category=category,
        elapsed_seconds=elapsed,
        actor_player_id=actor,
        target_player_id=target,
        actor_team_id=PLAYER_TEAMS.get(actor or ""),
        weapon_id=weapon_id if etype == CanonicalEventType.KILL else None,
        weapon_name=weapon if etype == CanonicalEventType.KILL else None,
        source_event_type=etype.value,
        source_reference=f"ctx#{idx}",
        metadata={"cause": cause} if cause else {},
    )


def _run_facts(
    events: list[Event],
    *,
    winner: str = "team_a",
    ending_reason: str = "ELIMINATION",
    ts_cap: CapabilityStatus = CapabilityStatus.VERIFIED,
    weapon_cap: CapabilityStatus = CapabilityStatus.VERIFIED,
    res_cap: CapabilityStatus = CapabilityStatus.VERIFIED,
    a_val: int = 15000,
    b_val: int = 15000,
    loadouts: list[PlayerLoadout] | None = None,
):
    rnd = Round(
        round_id="r:ctx:1",
        round_number=1,
        map_id="m:ctx",
        attacking_team_id="team_a",
        defending_team_id="team_b",
        winner_team_id=winner,
        ending_reason=ending_reason,
        start_loadouts=loadouts or [],
        team_equipment={
            "team_a": TeamEquipment(team_id="team_a", equipment_value=a_val, verified_player_count=5, comparison_eligible=True),
            "team_b": TeamEquipment(team_id="team_b", equipment_value=b_val, verified_player_count=5, comparison_eligible=True),
        },
        events=events,
        capabilities=DataCapability(
            ordered_kills=CapabilityStatus.VERIFIED,
            reliable_player_identities=CapabilityStatus.VERIFIED,
            reliable_alive_states=CapabilityStatus.VERIFIED,
            reliable_timestamps=ts_cap,
            starting_team_equipment_values=CapabilityStatus.VERIFIED,
            individual_loadouts=CapabilityStatus.VERIFIED,
            kill_weapons=weapon_cap,
            objective_events=CapabilityStatus.VERIFIED,
            resurrection_handling=res_cap,
            verified_round_outcomes=CapabilityStatus.VERIFIED,
        ),
        is_complete=True,
    )
    rs = reconstruct_round_state(rnd, player_teams=PLAYER_TEAMS, team_a_id="team_a", team_b_id="team_b")
    triggers, _, _, _ = evaluate_round_triggers(rnd, rs, player_teams=PLAYER_TEAMS)
    return extract_contextual_facts(rnd, rs, trigger_results=triggers, player_teams=PLAYER_TEAMS)


def test_opening_kill_excludes_self_kill_and_post_decision_events() -> None:
    events = [
        _ev(0, CanonicalEventType.KILL, actor="a1", target="a1", elapsed=10.0, weapon=None),  # self-kill ignored
        _ev(1, CanonicalEventType.KILL, actor="b1", target="a2", elapsed=15.0, weapon="Sheriff"),
        _ev(2, CanonicalEventType.KILL, actor="a3", target="b1", elapsed=20.0, weapon="Vandal"),
        _ev(3, CanonicalEventType.ROUND_DECIDED, elapsed=25.0, cause="ELIMINATION"),
        _ev(4, CanonicalEventType.KILL, actor="b2", target="a3", elapsed=26.0, category=EventCategory.POST_DECISION),
    ]
    facts = _run_facts(events, winner="team_a")
    opening = next(f for f in facts if f.fact_type.value == "OPENING_KILL")
    assert opening.payload.killer_id == "b1"
    assert opening.payload.victim_id == "a2"
    assert opening.payload.opening_lead_lost is True
    # Post-decision kill must never appear in any supporting_event_ids.
    assert all("ev:ctx:4" not in f.supporting_event_ids for f in facts)


def test_unanswered_sequence_timing_missing_timestamps_and_weapon_change() -> None:
    # Simultaneous timestamps (30.0s, 30.0s) + weapon change without pickup provenance claim
    loadouts = [
        PlayerLoadout(player_id="a1", team_id="team_a", starting_weapons=["Classic"], primary_weapon_name="Classic", total_value=0),
    ]
    events = [
        _ev(0, CanonicalEventType.KILL, actor="b1", target="a4", elapsed=20.0),
        _ev(1, CanonicalEventType.KILL, actor="b2", target="a5", elapsed=21.0),  # 3v5
        _ev(2, CanonicalEventType.KILL, actor="a1", target="b1", elapsed=30.0, weapon="Classic"),
        _ev(3, CanonicalEventType.KILL, actor="a1", target="b2", elapsed=30.0, weapon="Vandal"),  # weapon changed!
        _ev(4, CanonicalEventType.KILL, actor="a2", target="b3", elapsed=33.0, weapon=None, weapon_id=None),  # unknown weapon
        _ev(5, CanonicalEventType.ROUND_DECIDED, elapsed=34.0, cause="ELIMINATION"),
    ]
    facts = _run_facts(events, winner="team_a", weapon_cap=CapabilityStatus.PARTIAL, a_val=2000, b_val=19000, loadouts=loadouts)
    runs = [f for f in facts if f.fact_type.value == "UNANSWERED_ELIMINATION_SEQUENCE" and f.subject_team_id == "team_a"]
    assert len(runs) == 1
    assert runs[0].payload.duration_seconds == 3.0
    assert runs[0].payload.answering_kill_status == "NO_OPPOSING_KILL_IN_ROUND"

    w_change = next(f for f in facts if f.fact_type.value == "OBSERVED_WEAPON_CHANGE")
    assert w_change.payload.observed_kill_weapon == "Vandal"
    assert w_change.payload.acquisition_provenance == "UNOBSERVED"

    under_wep = next(f for f in facts if f.fact_type.value == "UNDER_EQUIPPED_KILL_WEAPONS")
    assert under_wep.payload.unknown_weapon_count == 1
    assert under_wep.payload.verified_priced_kill_count == 2  # Classic & Vandal resolved; third unknown
    assert under_wep.payload.team_equipment_disparity_verified is True
    assert under_wep.payload.opponent_held_weapon_unavailable is True

    # Missing timestamps -> duration_seconds must be None, never 0 or fabricated
    no_ts_events = [_ev(e.sequence_index, e.event_type, actor=e.actor_player_id, target=e.target_player_id, elapsed=None, weapon=e.weapon_name, cause=e.metadata.get("cause")) for e in events]
    no_ts_facts = _run_facts(no_ts_events, winner="team_a", ts_cap=CapabilityStatus.MISSING)
    no_ts_run = next(f for f in no_ts_facts if f.fact_type.value == "UNANSWERED_ELIMINATION_SEQUENCE" and f.subject_team_id == "team_a")
    assert no_ts_run.payload.duration_seconds is None
    assert no_ts_run.payload.answering_kill_status is None


def test_resurrection_contribution_and_objective_facts() -> None:
    events = [
        _ev(0, CanonicalEventType.KILL, actor="b1", target="a2", elapsed=20.0),
        _ev(1, CanonicalEventType.PLAYER_REVIVED, actor="a1", target="a2", elapsed=30.0),
        _ev(2, CanonicalEventType.SPIKE_PLANTED, actor="a2", elapsed=35.0),
        _ev(3, CanonicalEventType.SPIKE_DEFUSE_STARTED, actor="b1", elapsed=50.0),
        _ev(4, CanonicalEventType.SPIKE_DEFUSE_CHECKPOINT, actor="b1", elapsed=53.5),
        _ev(5, CanonicalEventType.SPIKE_DEFUSE_STOPPED, actor="b1", elapsed=54.0),
        _ev(6, CanonicalEventType.KILL, actor="a2", target="b1", elapsed=55.0),
        _ev(7, CanonicalEventType.SPIKE_DETONATED, elapsed=80.0),
        _ev(8, CanonicalEventType.ROUND_DECIDED, elapsed=80.1, cause="DETONATE"),
    ]
    facts = _run_facts(events, winner="team_a", ending_reason="DETONATE")
    res_fact = next(f for f in facts if f.fact_type.value == "RESURRECTION_IMPACT")
    assert res_fact.payload.revived_player_id == "a2"
    assert res_fact.payload.subsequent_kills_by_revived_player == 1
    assert res_fact.payload.subsequent_spike_plant_by_revived_player is True

    obj_fact = next(f for f in facts if f.fact_type.value == "OBJECTIVE_RESOLUTION")
    assert obj_fact.payload.objective_status == "DETONATED"
    assert obj_fact.payload.defuse_attempts == 1
    assert obj_fact.payload.defuse_interruptions == 1
    assert obj_fact.payload.defuse_checkpoints == 1
