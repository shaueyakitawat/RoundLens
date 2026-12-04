"""Unit tests for equipment and economy normalization."""

from __future__ import annotations

from app.engine.economy import (
    build_player_loadout,
    build_team_equipment,
    is_comparison_valid,
    resolve_patch_key,
    team_equipment_diff,
    team_equipment_ratio,
)
from app.schemas.equipment import ArmorCategory, LoadoutQualityStatus, ValuationMethod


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
