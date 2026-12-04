"""Unit tests for equipment and economy normalization."""

from __future__ import annotations

from app.engine.economy import (
    build_player_loadout,
    build_team_equipment,
    exact_team_equipment_ratio,
    is_comparison_valid,
    resolve_patch_key,
    team_equipment_diff,
    team_equipment_ratio,
)
from app.engine.upset_detector import evaluate_round_triggers
from app.schemas.capabilities import CapabilityStatus, DataCapability
from app.schemas.equipment import ArmorCategory, LoadoutQualityStatus, ValuationMethod
from app.schemas.events import CanonicalEventType, Event, EventCategory
from app.schemas.round import Round
from app.schemas.state import RoundState, StateSnapshot


def test_complete_comparable_loadouts_and_deduplication() -> None:
    a_loadouts = [
        build_player_loadout(
            player_id=f"a{i}",
            team_id="team_a",
            inventory_items=[
                ("G_VANDAL", "Vandal", "PRIMARY"),
                ("G_VANDAL", "Vandal", "PRIMARY"),  # duplicate entry must not double-count
                ("G_CLASSIC", "Classic", "SECONDARY"),
                ("G_MELEE", "Melee", "MELEE"),
                ("G_SPIKE", "SPIKE", "LEVEL"),
            ],
            armor_points=50,
            patch_key="8.07",
        )
        for i in range(1, 6)
    ]
    b_loadouts = [
        build_player_loadout(
            player_id=f"b{i}",
            team_id="team_b",
            inventory_items=[("G_CLASSIC", "Classic", "SECONDARY")],
            armor_points=0,
            patch_key="8.07",
        )
        for i in range(1, 6)
    ]
    assert a_loadouts[0].total_value == 3900
    assert a_loadouts[0].utility_value is None
    assert a_loadouts[0].valuation_method == ValuationMethod.DERIVED_WEAPON_PLUS_ARMOR
    assert "deduplicated_inventory_item:Vandal" in a_loadouts[0].notes

    team_a = build_team_equipment(team_id="team_a", loadouts=a_loadouts)
    team_b = build_team_equipment(team_id="team_b", loadouts=b_loadouts)
    assert is_comparison_valid(team_a, team_b)
    assert team_a.equipment_value == 19500
    assert team_b.equipment_value == 0
    assert team_equipment_diff(team_b, team_a) == -19500
    assert team_equipment_ratio(team_b, team_a) == 0.0
    # Zero denominator must return None, never ZeroDivisionError.
    assert team_equipment_ratio(team_a, team_b) is None


def test_damaged_armor_unknown_weapon_and_missing_loadout() -> None:
    heavy_dmg = build_player_loadout(
        player_id="p1",
        team_id="team_a",
        inventory_items=[("G_VANDAL", "Vandal", "PRIMARY")],
        armor_points=32.665802,
        patch_key="8.07",
    )
    assert heavy_dmg.armor_category == ArmorCategory.DAMAGED_HEAVY
    assert heavy_dmg.armor_price == 1000
    assert heavy_dmg.data_quality_status == LoadoutQualityStatus.PARTIAL

    below_25 = build_player_loadout(
        player_id="p2",
        team_id="team_a",
        inventory_items=[("G_VANDAL", "Vandal", "PRIMARY")],
        armor_points=23.67,
        patch_key="8.07",
    )
    assert below_25.armor_category == ArmorCategory.DAMAGED_LIGHT_OR_UNKNOWN
    assert below_25.total_value is None
    assert below_25.data_quality_status == LoadoutQualityStatus.UNCERTAIN

    unknown_wep = build_player_loadout(
        player_id="p3",
        team_id="team_a",
        inventory_items=[("G_NEW", "ExperimentalRifle", "PRIMARY")],
        armor_points=50,
        patch_key="8.07",
    )
    assert unknown_wep.total_value is None
    assert unknown_wep.data_quality_status == LoadoutQualityStatus.UNCERTAIN

    incomplete_team = build_team_equipment(team_id="team_a", loadouts=[heavy_dmg, below_25])
    assert not incomplete_team.comparison_eligible
    assert incomplete_team.equipment_value is None
    assert resolve_patch_key("08.07.00.2460481") == "8.07"
    assert resolve_patch_key("99.99.00") is None


def test_sidearm_non_promotion_missing_vs_empty_inventory_and_duplicate_loadouts() -> None:
    """Sidearms must never be labeled as primary weapons; missing inventory != empty []."""
    sidearm_only = build_player_loadout(
        player_id="p_eco",
        team_id="team_a",
        inventory_items=[("G_SHERIFF", "Sheriff", "SECONDARY")],
        armor_points=0,
        patch_key="8.07",
    )
    assert sidearm_only.primary_weapon_name is None
    assert sidearm_only.starting_weapons == ["Sheriff"]
    assert sidearm_only.total_value == 800

    # Slot precedence: PRIMARY Vandal wins over secondary slot
    rifle_and_sheriff = build_player_loadout(
        player_id="p_buy",
        team_id="team_a",
        inventory_items=[
            ("G_SHERIFF", "Sheriff", "SECONDARY"),
            ("G_VANDAL", "Vandal", "PRIMARY"),
        ],
        armor_points=50,
        patch_key="8.07",
    )
    assert rifle_and_sheriff.primary_weapon_name == "Vandal"

    # Explicit None (missing telemetry) != [] (classic eco)
    missing_inv = build_player_loadout(
        player_id="p_miss",
        team_id="team_a",
        inventory_items=None,
        armor_points=0,
        patch_key="8.07",
    )
    assert missing_inv.total_value is None
    assert missing_inv.data_quality_status == LoadoutQualityStatus.MISSING

    empty_inv = build_player_loadout(
        player_id="p_empty",
        team_id="team_a",
        inventory_items=[],
        armor_points=0,
        patch_key="8.07",
    )
    assert empty_inv.total_value == 0
    assert empty_inv.data_quality_status == LoadoutQualityStatus.VERIFIED

    # Duplicate player loadouts must reject team valuation
    dup_team = build_team_equipment(
        team_id="team_a",
        loadouts=[sidearm_only, sidearm_only, empty_inv, rifle_and_sheriff, sidearm_only],
    )
    assert not dup_team.comparison_eligible
    assert dup_team.equipment_value is None


def test_exact_economy_threshold_boundary_6001_vs_6000_and_zero() -> None:
    """Exact unrounded ratio <= 0.60 must distinguish 6001/10000 from 6000/10000 and 0/10000."""
    def _make_round_for_values(win_vals: list[int], lose_vals: list[int]) -> tuple[Round, RoundState]:
        from app.schemas.equipment import PlayerLoadout, TeamEquipment

        w_loadouts = [
            PlayerLoadout(
                player_id=f"w{i}",
                team_id="team_w",
                total_value=v,
                data_quality_status=LoadoutQualityStatus.VERIFIED,
                valuation_method=ValuationMethod.DERIVED_WEAPON_PLUS_ARMOR,
            )
            for i, v in enumerate(win_vals, start=1)
        ]
        l_loadouts = [
            PlayerLoadout(
                player_id=f"l{i}",
                team_id="team_l",
                total_value=v,
                data_quality_status=LoadoutQualityStatus.VERIFIED,
                valuation_method=ValuationMethod.DERIVED_WEAPON_PLUS_ARMOR,
            )
            for i, v in enumerate(lose_vals, start=1)
        ]
        te_w = build_team_equipment(team_id="team_w", loadouts=w_loadouts)
        te_l = build_team_equipment(team_id="team_l", loadouts=l_loadouts)
        ev_dec = Event(
            event_id="ev_dec",
            round_id="r:eco",
            sequence_index=0,
            event_type=CanonicalEventType.ROUND_DECIDED,
            event_category=EventCategory.COMPETITIVE,
            source_event_type="roundDecided",
            source_reference="seq:1",
        )
        rnd = Round(
            round_id="r:eco",
            round_number=5,
            map_id="m:eco",
            attacking_team_id="team_w",
            defending_team_id="team_l",
            winner_team_id="team_w",
            ending_reason="ELIMINATE",
            start_loadouts=w_loadouts + l_loadouts,
            team_equipment={"team_w": te_w, "team_l": te_l},
            events=[ev_dec],
            capabilities=DataCapability(
                ordered_kills=CapabilityStatus.VERIFIED,
                reliable_alive_states=CapabilityStatus.VERIFIED,
                starting_team_equipment_values=CapabilityStatus.VERIFIED,
                individual_loadouts=CapabilityStatus.VERIFIED,
                verified_round_outcomes=CapabilityStatus.VERIFIED,
            ),
        )
        init_snap = StateSnapshot(
            round_id="r:eco",
            event_id="init",
            sequence_index=-1,
            current_phase="IN_ROUND",
            team_a_surviving_count=5,
            team_b_surviving_count=5,
            team_a_active_count=5,
            team_b_active_count=5,
            numerical_advantage=0,
        )
        return rnd, RoundState(
            round_id="r:eco",
            team_a_id="team_w",
            team_b_id="team_l",
            initial_snapshot=init_snap,
            snapshots=[init_snap],
        )

    # 6001 / 10000 = 0.6001 -> must NOT trigger ECONOMY_UPSET (even though round(r, 3) is 0.600)
    pt = {**{f"w{i}": "team_w" for i in range(1, 6)}, **{f"l{i}": "team_l" for i in range(1, 6)}}
    rnd_above, rs_above = _make_round_for_values([1201, 1200, 1200, 1200, 1200], [2000] * 5)
    assert round(exact_team_equipment_ratio(rnd_above.team_equipment["team_w"], rnd_above.team_equipment["team_l"]), 3) == 0.6
    res_above, _, _, _ = evaluate_round_triggers(rnd_above, rs_above, player_teams=pt)
    econ_above = next(t for t in res_above if t.trigger_type.value == "ECONOMY_UPSET")
    assert econ_above.evaluation_status.value == "NOT_TRIGGERED"

    # 6000 / 10000 = 0.6000 -> MUST trigger ECONOMY_UPSET
    rnd_eq, rs_eq = _make_round_for_values([1200] * 5, [2000] * 5)
    res_eq, _, _, _ = evaluate_round_triggers(rnd_eq, rs_eq, player_teams=pt)
    econ_eq = next(t for t in res_eq if t.trigger_type.value == "ECONOMY_UPSET")
    assert econ_eq.evaluation_status.value == "TRIGGERED"

    # 0 / 10000 = 0.0 -> MUST trigger ECONOMY_UPSET cleanly
    rnd_zero, rs_zero = _make_round_for_values([0] * 5, [2000] * 5)
    res_zero, _, _, _ = evaluate_round_triggers(rnd_zero, rs_zero, player_teams=pt)
    econ_zero = next(t for t in res_zero if t.trigger_type.value == "ECONOMY_UPSET")
    assert econ_zero.evaluation_status.value == "TRIGGERED"
