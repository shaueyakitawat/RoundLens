"""Unit tests for deterministic upset detection and capability gating."""

from __future__ import annotations

from app.engine.round_state import reconstruct_round_state
from app.engine.trigger_config import TriggerConfig
from app.engine.upset_detector import evaluate_round_triggers
from app.schemas.capabilities import CapabilityStatus, DataCapability, DataQualityIssue, IssueSeverity
from app.schemas.equipment import ArmorCategory, LoadoutQualityStatus, PlayerLoadout, TeamEquipment, ValuationMethod
from app.schemas.events import CanonicalEventType, Event
from app.schemas.round import Round
from app.schemas.triggers import ClutchCategory, RoundClassification, TriggerEvaluationStatus, TriggerType

PLAYER_TEAMS = {f"a{i}": "team_a" for i in range(1, 6)} | {f"b{i}": "team_b" for i in range(1, 6)}


def _ev(
    idx: int,
    etype: CanonicalEventType,
    *,
    actor: str | None = None,
    target: str | None = None,
    elapsed: float | None = 10.0,
    cause: str | None = None,
) -> Event:
    return Event(
        event_id=f"ev:synth:{idx}",
        round_id="r:synth:1",
        sequence_index=idx,
        event_type=etype,
        elapsed_seconds=elapsed,
        actor_player_id=actor,
        target_player_id=target,
        actor_team_id=PLAYER_TEAMS.get(actor or ""),
        source_event_type=etype.value,
        source_reference=f"synth#{idx}",
        metadata={"cause": cause} if cause else {},
    )


def _equip_map(a_val: int | None, b_val: int | None, *, eligible: bool = True) -> dict[str, TeamEquipment]:
    return {
        "team_a": TeamEquipment(
            team_id="team_a",
            equipment_value=a_val,
            verified_player_count=5 if eligible else 4,
            comparison_eligible=eligible and a_val is not None,
        ),
        "team_b": TeamEquipment(
            team_id="team_b",
            equipment_value=b_val,
            verified_player_count=5 if eligible else 4,
            comparison_eligible=eligible and b_val is not None,
        ),
    }


def _caps(*, equip: CapabilityStatus = CapabilityStatus.VERIFIED) -> DataCapability:
    return DataCapability(
        ordered_kills=CapabilityStatus.VERIFIED,
        reliable_player_identities=CapabilityStatus.VERIFIED,
        reliable_alive_states=CapabilityStatus.VERIFIED,
        reliable_timestamps=CapabilityStatus.VERIFIED,
        starting_team_equipment_values=equip,
        individual_loadouts=equip,
        kill_weapons=CapabilityStatus.VERIFIED,
        objective_events=CapabilityStatus.VERIFIED,
        verified_round_outcomes=CapabilityStatus.VERIFIED,
    )


def _eval(
    events: list[Event],
    *,
    winner: str = "team_a",
    ending_reason: str = "ELIMINATION",
    a_val: int | None = 15000,
    b_val: int | None = 15000,
    equip_eligible: bool = True,
    equip_cap: CapabilityStatus = CapabilityStatus.VERIFIED,
    cfg: TriggerConfig | None = None,
):
    rnd = Round(
        round_id="r:synth:1",
        round_number=1,
        map_id="m:synth",
        attacking_team_id="team_a",
        defending_team_id="team_b",
        winner_team_id=winner,
        ending_reason=ending_reason,
        team_equipment=_equip_map(a_val, b_val, eligible=equip_eligible),
        events=events,
        capabilities=_caps(equip=equip_cap),
        is_complete=True,
    )
    rs = reconstruct_round_state(rnd, player_teams=PLAYER_TEAMS, team_a_id="team_a", team_b_id="team_b")
    results, cls, primary, incomplete = evaluate_round_triggers(rnd, rs, player_teams=PLAYER_TEAMS, config=cfg)
    return {r.trigger_type: r for r in results}, cls, primary, incomplete


def test_5v3_and_4v2_advantage_reversal_and_objective_win_reversal() -> None:
    # Team B leads 5v3 after 2 kills, Team A wins 3v0 -> ADVANTAGE_REVERSAL
    events_5v3 = [
        _ev(0, CanonicalEventType.KILL, actor="b1", target="a1", elapsed=20.0),
        _ev(1, CanonicalEventType.KILL, actor="b2", target="a2", elapsed=22.0),  # 3v5
        _ev(2, CanonicalEventType.KILL, actor="a3", target="b1", elapsed=30.0),
        _ev(3, CanonicalEventType.KILL, actor="a3", target="b2", elapsed=31.0),  # parity 3v3
        _ev(4, CanonicalEventType.KILL, actor="a4", target="b3", elapsed=32.0),
        _ev(5, CanonicalEventType.KILL, actor="a4", target="b4", elapsed=35.0),
        _ev(6, CanonicalEventType.KILL, actor="a5", target="b5", elapsed=36.0),
        _ev(7, CanonicalEventType.ROUND_DECIDED, elapsed=36.1, cause="ELIMINATION"),
    ]
    res, cls, primary, _ = _eval(events_5v3, winner="team_a")
    assert cls == RoundClassification.UPSET
    assert primary == TriggerType.ADVANTAGE_REVERSAL
    assert res[TriggerType.ADVANTAGE_REVERSAL].evaluation_status == TriggerEvaluationStatus.TRIGGERED
    assert res[TriggerType.ADVANTAGE_REVERSAL].structured_trigger_details["maximum_verified_advantage"]["margin"] == 2
    assert res[TriggerType.ADVANTAGE_REVERSAL].structured_trigger_details["parity_restored"] is True

    # Objective win while loser still holds 4v2 lead without parity restoration
    events_obj_rev = [
        _ev(0, CanonicalEventType.SPIKE_PLANTED, actor="a1", elapsed=30.0),
        _ev(1, CanonicalEventType.KILL, actor="b1", target="a1", elapsed=35.0),
        _ev(2, CanonicalEventType.KILL, actor="b2", target="a2", elapsed=36.0),  # 3v5
        _ev(3, CanonicalEventType.KILL, actor="a3", target="b1", elapsed=40.0),  # 3v4
        _ev(4, CanonicalEventType.KILL, actor="b2", target="a3", elapsed=45.0),  # 2v4
        _ev(5, CanonicalEventType.SPIKE_DETONATED, elapsed=75.0),
        _ev(6, CanonicalEventType.ROUND_DECIDED, elapsed=75.1, cause="DETONATE"),
    ]
    res_obj, cls_obj, _, _ = _eval(events_obj_rev, winner="team_a", ending_reason="DETONATE")
    assert cls_obj == RoundClassification.UPSET
    det = res_obj[TriggerType.ADVANTAGE_REVERSAL].structured_trigger_details
    assert det["parity_restored"] is False
    assert det["objective_win_with_loser_surviving"] is True


def test_conventional_1v2_1v3_and_objective_clutch_and_recovery_suppression() -> None:
    # 1v3 conventional clutch (Team A down 1v3 then wins)
    events_1v3 = [
        _ev(0, CanonicalEventType.KILL, actor="b1", target="a1", elapsed=20.0),
        _ev(1, CanonicalEventType.KILL, actor="b2", target="a2", elapsed=21.0),
        _ev(2, CanonicalEventType.KILL, actor="b3", target="a3", elapsed=22.0),
        _ev(3, CanonicalEventType.KILL, actor="b1", target="a4", elapsed=23.0),  # 1v5
        _ev(4, CanonicalEventType.KILL, actor="a5", target="b4", elapsed=25.0),  # 1v4
        _ev(5, CanonicalEventType.KILL, actor="a5", target="b5", elapsed=27.0),  # 1v3
        _ev(6, CanonicalEventType.KILL, actor="a5", target="b1", elapsed=30.0),  # 1v2
        _ev(7, CanonicalEventType.KILL, actor="a5", target="b2", elapsed=32.0),  # 1v1
        _ev(8, CanonicalEventType.KILL, actor="a5", target="b3", elapsed=34.0),  # 1v0
        _ev(9, CanonicalEventType.ROUND_DECIDED, elapsed=34.1, cause="ELIMINATION"),
    ]
    res, cls, primary, _ = _eval(events_1v3, winner="team_a")
    assert cls == RoundClassification.UPSET
    assert primary == TriggerType.CLUTCH
    cd = res[TriggerType.CLUTCH].structured_trigger_details
    assert cd["clutch_player_id"] == "a5"
    assert cd["opponent_count"] == 5
    assert cd["clutch_category"] == ClutchCategory.CONVENTIONAL_ELIMINATION.value

    # Objective-based 1v2 clutch (player dies before detonation)
    events_obj_clutch = [
        _ev(0, CanonicalEventType.SPIKE_PLANTED, actor="a5", elapsed=30.0),
        _ev(1, CanonicalEventType.KILL, actor="b1", target="a1", elapsed=35.0),
        _ev(2, CanonicalEventType.KILL, actor="b2", target="a2", elapsed=36.0),
        _ev(3, CanonicalEventType.KILL, actor="b3", target="a3", elapsed=37.0),
        _ev(4, CanonicalEventType.KILL, actor="b3", target="a4", elapsed=38.0),  # a5 1v5 -> reduce
        _ev(5, CanonicalEventType.KILL, actor="a5", target="b3", elapsed=40.0),
        _ev(6, CanonicalEventType.KILL, actor="a5", target="b4", elapsed=42.0),
        _ev(7, CanonicalEventType.KILL, actor="a5", target="b5", elapsed=44.0),  # 1v2
        _ev(8, CanonicalEventType.KILL, actor="b1", target="a5", elapsed=70.0),  # 0v2
        _ev(9, CanonicalEventType.SPIKE_DETONATED, elapsed=75.0),
        _ev(10, CanonicalEventType.ROUND_DECIDED, elapsed=75.1, cause="DETONATE"),
    ]
    res_oc, _, _, _ = _eval(events_obj_clutch, winner="team_a", ending_reason="DETONATE")
    assert res_oc[TriggerType.CLUTCH].evaluation_status == TriggerEvaluationStatus.TRIGGERED
    assert res_oc[TriggerType.CLUTCH].structured_trigger_details["clutch_category"] == ClutchCategory.OBJECTIVE_BASED.value

    # Teammate revived AFTER 1v2 and gets a kill -> solo CLUTCH suppressed
    events_rev_assist = [
        _ev(0, CanonicalEventType.KILL, actor="b1", target="a1", elapsed=20.0),
        _ev(1, CanonicalEventType.KILL, actor="b1", target="a2", elapsed=21.0),
        _ev(2, CanonicalEventType.KILL, actor="b1", target="a3", elapsed=22.0),
        _ev(3, CanonicalEventType.KILL, actor="b1", target="a4", elapsed=23.0),  # a5 1v5
        _ev(4, CanonicalEventType.PLAYER_REVIVED, actor="a5", target="a4", elapsed=26.0),
        _ev(5, CanonicalEventType.KILL, actor="a4", target="b1", elapsed=30.0),
        _ev(6, CanonicalEventType.KILL, actor="a4", target="b2", elapsed=31.0),
        _ev(7, CanonicalEventType.KILL, actor="a5", target="b3", elapsed=32.0),
        _ev(8, CanonicalEventType.KILL, actor="a5", target="b4", elapsed=33.0),
        _ev(9, CanonicalEventType.KILL, actor="a5", target="b5", elapsed=34.0),
        _ev(10, CanonicalEventType.ROUND_DECIDED, elapsed=34.1, cause="ELIMINATION"),
    ]
    res_ra, cls_ra, _, _ = _eval(events_rev_assist, winner="team_a")
    assert res_ra[TriggerType.CLUTCH].evaluation_status == TriggerEvaluationStatus.NOT_TRIGGERED
    assert res_ra[TriggerType.CLUTCH].structured_trigger_details.get("suppressed_solo_clutch") is True
    assert res_ra[TriggerType.ADVANTAGE_REVERSAL].evaluation_status == TriggerEvaluationStatus.TRIGGERED
    assert cls_ra == RoundClassification.UPSET


def test_ambiguous_downed_state_suppresses_conventional_clutch_and_reversal() -> None:
    # Team A has 2 players, a2 is DOWNED (leaving active 1v2), then a2 recovers and wins 2v0.
    events_downed = [
        _ev(0, CanonicalEventType.KILL, actor="b1", target="a3", elapsed=20.0),
        _ev(1, CanonicalEventType.KILL, actor="b2", target="a4", elapsed=21.0),
        _ev(2, CanonicalEventType.KILL, actor="b3", target="a5", elapsed=22.0),  # 2v5
        _ev(3, CanonicalEventType.KILL, actor="a1", target="b3", elapsed=23.0),
        _ev(4, CanonicalEventType.KILL, actor="a1", target="b4", elapsed=24.0),
        _ev(5, CanonicalEventType.KILL, actor="a1", target="b5", elapsed=25.0),  # 2v2
        _ev(6, CanonicalEventType.PLAYER_DOWNED, actor="b1", target="a2", elapsed=26.0),  # active 1v2 while surviving 2v2
        _ev(7, CanonicalEventType.PLAYER_RECOVERED, actor="a1", target="a2", elapsed=30.0),
        _ev(8, CanonicalEventType.KILL, actor="a1", target="b1", elapsed=31.0),
        _ev(9, CanonicalEventType.KILL, actor="a2", target="b2", elapsed=32.0),
        _ev(10, CanonicalEventType.ROUND_DECIDED, elapsed=32.1, cause="ELIMINATION"),
    ]
    res, _, _, _ = _eval(events_downed, winner="team_a")
    # Reversal WAS clean at 2v5 (before any downed state), while 1v2 ONLY happened with downed teammate -> UNEVALUABLE.
    assert res[TriggerType.ADVANTAGE_REVERSAL].evaluation_status == TriggerEvaluationStatus.TRIGGERED
    assert res[TriggerType.CLUTCH].evaluation_status == TriggerEvaluationStatus.UNEVALUABLE
    assert res[TriggerType.CLUTCH].reason_for_unevaluable == "ambiguous_downed_state_during_clutch_interval"


def test_economy_threshold_boundary_zero_denominator_and_indeterminate_vs_normal() -> None:
    norm_events = [
        _ev(0, CanonicalEventType.KILL, actor="a1", target="b1", elapsed=20.0),
        _ev(1, CanonicalEventType.ROUND_DECIDED, elapsed=25.0, cause="ELIMINATION"),
    ]
    # Below 0.60 (5900 / 10000 = 0.59) -> TRIGGERED
    res_lt, _, _, _ = _eval(norm_events, a_val=5900, b_val=10000)
    assert res_lt[TriggerType.ECONOMY_UPSET].evaluation_status == TriggerEvaluationStatus.TRIGGERED

    # Equal to 0.60 (6000 / 10000 = 0.60) -> TRIGGERED
    res_eq, _, _, _ = _eval(norm_events, a_val=6000, b_val=10000)
    assert res_eq[TriggerType.ECONOMY_UPSET].evaluation_status == TriggerEvaluationStatus.TRIGGERED

    # Above 0.60 (6100 / 10000 = 0.61) -> NOT_TRIGGERED and overall NORMAL
    res_gt, cls_gt, _, _ = _eval(norm_events, a_val=6100, b_val=10000)
    assert res_gt[TriggerType.ECONOMY_UPSET].evaluation_status == TriggerEvaluationStatus.NOT_TRIGGERED
    assert cls_gt == RoundClassification.NORMAL

    # Zero denominator -> UNEVALUABLE and overall INDETERMINATE (not NORMAL)
    res_zero, cls_zero, _, inc_zero = _eval(norm_events, a_val=5000, b_val=0)
    assert res_zero[TriggerType.ECONOMY_UPSET].evaluation_status == TriggerEvaluationStatus.UNEVALUABLE
    assert cls_zero == RoundClassification.INDETERMINATE
    assert inc_zero is True

    # Breeze R17-style incomplete loadout -> ECONOMY_UPSET UNEVALUABLE, clutch/reversal remain NOT_TRIGGERED -> INDETERMINATE
    res_incomp, cls_incomp, _, _ = _eval(
        norm_events,
        a_val=None,
        b_val=10000,
        equip_eligible=False,
        equip_cap=CapabilityStatus.UNRELIABLE,
    )
    assert res_incomp[TriggerType.ECONOMY_UPSET].evaluation_status == TriggerEvaluationStatus.UNEVALUABLE
    assert res_incomp[TriggerType.ADVANTAGE_REVERSAL].evaluation_status == TriggerEvaluationStatus.NOT_TRIGGERED
    assert res_incomp[TriggerType.CLUTCH].evaluation_status == TriggerEvaluationStatus.NOT_TRIGGERED
    assert cls_incomp == RoundClassification.INDETERMINATE


def test_multiple_simultaneous_triggers_priority() -> None:
    events = [
        _ev(0, CanonicalEventType.KILL, actor="b1", target="a1", elapsed=20.0),
        _ev(1, CanonicalEventType.KILL, actor="b2", target="a2", elapsed=21.0),
        _ev(2, CanonicalEventType.KILL, actor="b3", target="a3", elapsed=22.0),
        _ev(3, CanonicalEventType.KILL, actor="b4", target="a4", elapsed=23.0),  # a5 1v5
        _ev(4, CanonicalEventType.KILL, actor="a5", target="b1", elapsed=25.0),
        _ev(5, CanonicalEventType.KILL, actor="a5", target="b2", elapsed=26.0),
        _ev(6, CanonicalEventType.KILL, actor="a5", target="b3", elapsed=27.0),
        _ev(7, CanonicalEventType.KILL, actor="a5", target="b4", elapsed=28.0),
        _ev(8, CanonicalEventType.KILL, actor="a5", target="b5", elapsed=29.0),
        _ev(9, CanonicalEventType.ROUND_DECIDED, elapsed=29.1, cause="ELIMINATION"),
    ]
    res, cls, primary, _ = _eval(events, winner="team_a", a_val=3000, b_val=18000)
    assert cls == RoundClassification.UPSET
    assert primary == TriggerType.CLUTCH  # CLUTCH > ADVANTAGE_REVERSAL > ECONOMY_UPSET
    assert all(r.evaluation_status == TriggerEvaluationStatus.TRIGGERED for r in res.values())


def test_phase4a1_edge_cases_outcome_gate_unknown_winner_and_post_revive_clutch() -> None:
    from app.schemas.capabilities import DataCapability
    from app.schemas.equipment import TeamEquipment
    from app.schemas.round import Round
    from app.engine.round_state import reconstruct_round_state
    from app.engine.upset_detector import evaluate_round_triggers

    norm_events = [
        _ev(0, CanonicalEventType.KILL, actor="a1", target="b1", elapsed=20.0),
        _ev(1, CanonicalEventType.ROUND_DECIDED, elapsed=25.0, cause="ELIMINATION"),
    ]
    pt = {f"a{i}": "team_a" for i in range(1, 6)} | {f"b{i}": "team_b" for i in range(1, 6)}

    # 1. ECONOMY_UPSET requires verified_round_outcomes == VERIFIED
    unverified_round = Round(
        round_id="r:unv_out",
        round_number=1,
        map_id="m:1",
        attacking_team_id="team_a",
        defending_team_id="team_b",
        winner_team_id="team_a",
        ending_reason="ELIMINATION",
        capabilities=DataCapability(
            ordered_kills=CapabilityStatus.VERIFIED,
            reliable_alive_states=CapabilityStatus.VERIFIED,
            verified_round_outcomes=CapabilityStatus.UNRELIABLE,
            starting_team_equipment_values=CapabilityStatus.VERIFIED,
        ),
        team_equipment={
            "team_a": TeamEquipment(team_id="team_a", equipment_value=3000, comparison_eligible=True),
            "team_b": TeamEquipment(team_id="team_b", equipment_value=19000, comparison_eligible=True),
        },
        events=norm_events,
    )
    rs_unv = reconstruct_round_state(unverified_round, player_teams=pt, team_a_id="team_a", team_b_id="team_b")
    tr_unv, cls_unv, _, _ = evaluate_round_triggers(unverified_round, rs_unv, player_teams=pt)
    econ_res = next(t for t in tr_unv if t.trigger_type == TriggerType.ECONOMY_UPSET)
    assert econ_res.evaluation_status == TriggerEvaluationStatus.UNEVALUABLE
    assert "verified_round_outcomes" in (econ_res.reason_for_unevaluable or "")
    assert cls_unv == RoundClassification.INDETERMINATE

    # 2. Unknown winner identity -> UNEVALUABLE across all 3 triggers
    bad_winner_rnd = unverified_round.model_copy(
        update={
            "winner_team_id": "team_unknown",
            "capabilities": unverified_round.capabilities.model_copy(
                update={"verified_round_outcomes": CapabilityStatus.VERIFIED}
            ),
        }
    )
    tr_bad_w, cls_bad_w, _, _ = evaluate_round_triggers(bad_winner_rnd, rs_unv, player_teams=pt)
    assert cls_bad_w == RoundClassification.INDETERMINATE
    assert all(t.evaluation_status == TriggerEvaluationStatus.UNEVALUABLE for t in tr_bad_w)
    assert all("unknown_winner_team_identity" in (t.reason_for_unevaluable or "") for t in tr_bad_w)

    # 3. Multiple clutch intervals after resurrection: a1 hits 1v5 -> revives a2 -> a2 gets kills
    # -> a2 later enters clean post-resurrection 1v2 and wins cleanly with chronological decisive IDs.
    post_rev_events = [
        _ev(0, CanonicalEventType.KILL, actor="b1", target="a3", elapsed=10.0),
        _ev(1, CanonicalEventType.KILL, actor="b1", target="a4", elapsed=11.0),
        _ev(2, CanonicalEventType.KILL, actor="b1", target="a5", elapsed=12.0),
        _ev(3, CanonicalEventType.KILL, actor="b2", target="a2", elapsed=13.0),
        _ev(4, CanonicalEventType.PLAYER_REVIVED, actor="a1", target="a2", elapsed=18.0),
        _ev(5, CanonicalEventType.KILL, actor="a2", target="b3", elapsed=20.0),
        _ev(6, CanonicalEventType.KILL, actor="a1", target="b4", elapsed=21.0),
        _ev(7, CanonicalEventType.KILL, actor="a1", target="b5", elapsed=22.0),
        _ev(8, CanonicalEventType.KILL, actor="b1", target="a1", elapsed=25.0),
        _ev(9, CanonicalEventType.KILL, actor="a2", target="b1", elapsed=27.0),
        _ev(10, CanonicalEventType.KILL, actor="a2", target="b2", elapsed=29.0),
        _ev(11, CanonicalEventType.ROUND_DECIDED, elapsed=29.1, cause="ELIMINATION"),
    ]
    res_pr, cls_pr, pri_pr, _ = _eval(post_rev_events, winner="team_a")
    assert cls_pr == RoundClassification.UPSET
    assert pri_pr == TriggerType.CLUTCH
    cd_pr = res_pr[TriggerType.CLUTCH].structured_trigger_details
    assert cd_pr["clutch_player_id"] == "a2"
    assert cd_pr["initial_opponent_count"] == 2
    assert cd_pr["opponent_count"] == 2
    assert res_pr[TriggerType.CLUTCH].decisive_event_ids == ["ev:synth:9", "ev:synth:10", "ev:synth:11"]
