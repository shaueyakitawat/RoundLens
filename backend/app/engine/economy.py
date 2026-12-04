"""Deterministic equipment and economy normalization helpers (no trigger rules)."""

from __future__ import annotations

from dataclasses import dataclass

from app.schemas.equipment import (
    ArmorCategory,
    LoadoutQualityStatus,
    PlayerLoadout,
    TeamEquipment,
    ValuationMethod,
)

# Verified VALORANT Patch 8.07 (Episode 8) weapon credit prices.
# Source: VALORANT Episode 8.07 live patch rules (Outlaw 2400, Judge 1850, Shorty 300).
PATCH_8_07_WEAPON_PRICES: dict[str, int] = {
    "Classic": 0,
    "Shorty": 300,
    "Frenzy": 450,
    "Ghost": 500,
    "Sheriff": 800,
    "Stinger": 1100,
    "Spectre": 1600,
    "Bucky": 850,
    "Judge": 1850,
    "Bulldog": 2050,
    "Guardian": 2250,
    "Phantom": 2900,
    "Vandal": 2900,
    "Marshal": 950,
    "Outlaw": 2400,
    "Operator": 4700,
    "Ares": 1600,
    "Odin": 3200,
    "Melee": 0,
}

PRICE_REGISTRY_BY_PATCH: dict[str, dict[str, int]] = {
    "8.07": PATCH_8_07_WEAPON_PRICES,
}

# Verified non-weapon items in player snapshots that carry 0 weapon cost.
NON_WEAPON_INVENTORY_ITEMS = {"SPIKE", "Melee"}
SIDEARM_WEAPON_NAMES = {"Classic", "Shorty", "Frenzy", "Ghost", "Sheriff"}


@dataclass(frozen=True)
class ArmorValuation:
    """Result of classifying and pricing starting armor points."""

    category: ArmorCategory
    price: int | None
    quality: LoadoutQualityStatus
    note: str | None = None


def resolve_patch_key(game_version: str | None) -> str | None:
    """Map a gameVersion string like '08.07.00.2460481' to a verified price-registry key."""
    if not game_version:
        return None
    parts = game_version.split(".")
    if len(parts) >= 2:
        try:
            major = int(parts[0])
            minor = int(parts[1])
            key = f"{major}.{minor:02d}"
            if key in PRICE_REGISTRY_BY_PATCH:
                return key
        except ValueError:
            return None
    return None


def valuate_armor(armor_points: float | int | None) -> ArmorValuation:
    """Classify and conservatively value starting shield points."""
    if armor_points is None:
        return ArmorValuation(
            category=ArmorCategory.UNKNOWN,
            price=None,
            quality=LoadoutQualityStatus.MISSING,
            note="missing_armor_points",
        )

    value = float(armor_points)
    if value < 0 or value > 50.0:
        return ArmorValuation(
            category=ArmorCategory.UNKNOWN,
            price=None,
            quality=LoadoutQualityStatus.UNCERTAIN,
            note=f"out_of_range_armor:{value}",
        )
    if value == 0.0:
        return ArmorValuation(ArmorCategory.NONE, 0, LoadoutQualityStatus.VERIFIED)
    if value == 25.0:
        return ArmorValuation(ArmorCategory.LIGHT, 400, LoadoutQualityStatus.VERIFIED)
    if value == 50.0:
        return ArmorValuation(ArmorCategory.HEAVY, 1000, LoadoutQualityStatus.VERIFIED)
    if 25.0 < value < 50.0:
        # Light armor caps at 25 points; >25 must be carried-over damaged Heavy armor.
        return ArmorValuation(
            category=ArmorCategory.DAMAGED_HEAVY,
            price=1000,
            quality=LoadoutQualityStatus.PARTIAL,
            note=f"damaged_heavy_armor_nominal_1000:{value:.2f}",
        )
    # 0 < value < 25 could be damaged Light or heavily damaged Heavy armor without buy-history proof.
    return ArmorValuation(
        category=ArmorCategory.DAMAGED_LIGHT_OR_UNKNOWN,
        price=None,
        quality=LoadoutQualityStatus.UNCERTAIN,
        note=f"ambiguous_damaged_armor_below_25:{value:.2f}",
    )


def build_player_loadout(
    *,
    player_id: str,
    team_id: str,
    inventory_items: list[tuple[str | None, str | None, str | None]] | None,
    armor_points: float | int | None,
    patch_key: str | None = "8.07",
) -> PlayerLoadout:
    """Build a PlayerLoadout from (guid, display_name, slot) tuples and starting armor.

    Utility/ability costs are intentionally excluded (utility_value=None) and the
    valuation method is explicitly labelled DERIVED_WEAPON_PLUS_ARMOR.
    """
    notes: list[str] = ["utility_excluded"]
    price_table = PRICE_REGISTRY_BY_PATCH.get(patch_key or "")
    if price_table is None:
        return PlayerLoadout(
            player_id=player_id,
            team_id=team_id,
            starting_armor_points=float(armor_points) if armor_points is not None else None,
            valuation_method=ValuationMethod.UNAVAILABLE,
            data_quality_status=LoadoutQualityStatus.MISSING,
            notes=[*notes, f"unsupported_patch_prices:{patch_key}"],
        )

    if inventory_items is None:
        return PlayerLoadout(
            player_id=player_id,
            team_id=team_id,
            starting_armor_points=float(armor_points) if armor_points is not None else None,
            valuation_method=ValuationMethod.DERIVED_WEAPON_PLUS_ARMOR,
            data_quality_status=LoadoutQualityStatus.MISSING,
            notes=[*notes, "missing_inventory_data"],
        )

    seen_keys: set[tuple[str | None, str | None]] = set()
    weapon_names: list[str] = []
    primary_weapon_id: str | None = None
    primary_weapon_name: str | None = None
    weapon_price = 0
    weapon_quality = LoadoutQualityStatus.VERIFIED

    for guid, name, slot in inventory_items:
        if name is None or not str(name).strip():
            # Unresolved/missing item metadata cannot be safely valued as zero-cost.
            weapon_quality = LoadoutQualityStatus.UNCERTAIN
            notes.append(f"unresolved_inventory_item:{guid or 'unknown'}")
            continue
        clean_name = str(name).strip()
        if clean_name in NON_WEAPON_INVENTORY_ITEMS:
            continue
        dedup_key = (slot, guid or clean_name)
        if dedup_key in seen_keys:
            notes.append(f"deduplicated_inventory_item:{clean_name}")
            continue
        seen_keys.add(dedup_key)
        weapon_names.append(clean_name)

        # Explicit PRIMARY slot takes unconditional precedence; never mislabel sidearms as primary.
        if slot == "PRIMARY" and clean_name not in SIDEARM_WEAPON_NAMES:
            if primary_weapon_name is None:
                primary_weapon_id = guid
                primary_weapon_name = clean_name
        elif slot is None and clean_name not in SIDEARM_WEAPON_NAMES and primary_weapon_name is None:
            # Do not infer primary from inventory order when slots are absent unless unambiguous non-sidearm & unslotted.
            # Keep unknown when slot semantics are missing in mixed inventories.
            pass

        if clean_name not in price_table:
            weapon_quality = LoadoutQualityStatus.UNCERTAIN
            notes.append(f"unknown_weapon_price:{clean_name}")
        else:
            weapon_price += price_table[clean_name]

    armor_val = valuate_armor(armor_points)
    if armor_val.note:
        notes.append(armor_val.note)

    if weapon_quality == LoadoutQualityStatus.UNCERTAIN or armor_val.price is None:
        final_quality = (
            LoadoutQualityStatus.MISSING
            if armor_val.quality == LoadoutQualityStatus.MISSING
            else LoadoutQualityStatus.UNCERTAIN
        )
        return PlayerLoadout(
            player_id=player_id,
            team_id=team_id,
            starting_weapons=weapon_names,
            primary_weapon_id=primary_weapon_id,
            primary_weapon_name=primary_weapon_name,
            starting_armor_points=float(armor_points) if armor_points is not None else None,
            armor_category=armor_val.category,
            weapon_price=weapon_price if weapon_quality == LoadoutQualityStatus.VERIFIED else None,
            armor_price=armor_val.price,
            utility_value=None,
            total_value=None,
            valuation_method=ValuationMethod.DERIVED_WEAPON_PLUS_ARMOR,
            data_quality_status=final_quality,
            notes=notes,
        )

    final_quality = (
        LoadoutQualityStatus.PARTIAL
        if armor_val.quality == LoadoutQualityStatus.PARTIAL
        else LoadoutQualityStatus.VERIFIED
    )
    return PlayerLoadout(
        player_id=player_id,
        team_id=team_id,
        starting_weapons=weapon_names,
        primary_weapon_id=primary_weapon_id,
        primary_weapon_name=primary_weapon_name,
        starting_armor_points=float(armor_points) if armor_points is not None else None,
        armor_category=armor_val.category,
        weapon_price=weapon_price,
        armor_price=armor_val.price,
        utility_value=None,
        total_value=weapon_price + armor_val.price,
        valuation_method=ValuationMethod.DERIVED_WEAPON_PLUS_ARMOR,
        data_quality_status=final_quality,
        notes=notes,
    )


def build_team_equipment(
    *,
    team_id: str,
    loadouts: list[PlayerLoadout],
    expected_player_count: int = 5,
) -> TeamEquipment:
    """Aggregate comparable team equipment values only when unique expected players are valued."""
    team_loadouts = [lo for lo in loadouts if lo.team_id == team_id]
    missing_fields: list[str] = ["utility_value"]
    notes: list[str] = []

    unique_pids = {lo.player_id for lo in team_loadouts}
    if len(unique_pids) != len(team_loadouts):
        missing_fields.append("duplicate_or_conflicting_player_loadouts")
        notes.append("duplicate_or_conflicting_player_loadouts")
        return TeamEquipment(
            team_id=team_id,
            equipment_value=None,
            verified_player_count=0,
            expected_player_count=expected_player_count,
            valuation_method=ValuationMethod.DERIVED_WEAPON_PLUS_ARMOR,
            missing_fields=missing_fields,
            comparison_eligible=False,
            notes=notes,
        )

    if len(team_loadouts) != expected_player_count:
        missing_fields.append("missing_player_loadouts" if len(team_loadouts) < expected_player_count else "unexpected_player_count")
        notes.append(f"found_{len(team_loadouts)}_of_{expected_player_count}_loadouts")
        return TeamEquipment(
            team_id=team_id,
            equipment_value=None,
            verified_player_count=sum(1 for lo in team_loadouts if lo.total_value is not None),
            expected_player_count=expected_player_count,
            valuation_method=ValuationMethod.DERIVED_WEAPON_PLUS_ARMOR,
            missing_fields=missing_fields,
            comparison_eligible=False,
            notes=notes,
        )

    valued = [lo.total_value for lo in team_loadouts if lo.total_value is not None]
    for lo in team_loadouts:
        if lo.data_quality_status in (LoadoutQualityStatus.UNCERTAIN, LoadoutQualityStatus.MISSING):
            notes.append(f"{lo.player_id}:{lo.data_quality_status.value}")

    if len(valued) != expected_player_count:
        missing_fields.append("unpriced_or_ambiguous_player_equipment")
        return TeamEquipment(
            team_id=team_id,
            equipment_value=None,
            verified_player_count=len(valued),
            expected_player_count=expected_player_count,
            valuation_method=ValuationMethod.DERIVED_WEAPON_PLUS_ARMOR,
            missing_fields=missing_fields,
            comparison_eligible=False,
            notes=notes,
        )

    return TeamEquipment(
        team_id=team_id,
        equipment_value=sum(valued),
        verified_player_count=len(valued),
        expected_player_count=expected_player_count,
        valuation_method=ValuationMethod.DERIVED_WEAPON_PLUS_ARMOR,
        missing_fields=missing_fields,
        comparison_eligible=True,
        notes=notes,
    )


def is_comparison_valid(team_a: TeamEquipment | None, team_b: TeamEquipment | None) -> bool:
    """Verify two TeamEquipment records share a compatible valuation method and valid totals."""
    if not team_a or not team_b:
        return False
    if not (team_a.comparison_eligible and team_b.comparison_eligible):
        return False
    if team_a.equipment_value is None or team_b.equipment_value is None:
        return False
    if team_a.valuation_method != team_b.valuation_method:
        return False
    return True


def team_equipment_diff(team_a: TeamEquipment | None, team_b: TeamEquipment | None) -> int | None:
    """Return team_a.equipment_value - team_b.equipment_value if comparably valued."""
    if not is_comparison_valid(team_a, team_b):
        return None
    assert team_a is not None and team_b is not None
    assert team_a.equipment_value is not None and team_b.equipment_value is not None
    return team_a.equipment_value - team_b.equipment_value


def exact_team_equipment_ratio(
    numerator: TeamEquipment | None,
    denominator: TeamEquipment | None,
) -> float | None:
    """Return unrounded numerator / denominator for threshold comparisons when valid and > 0."""
    if not is_comparison_valid(numerator, denominator):
        return None
    assert numerator is not None and denominator is not None
    assert numerator.equipment_value is not None and denominator.equipment_value is not None
    if denominator.equipment_value <= 0:
        return None
    return numerator.equipment_value / denominator.equipment_value


def team_equipment_ratio(
    numerator: TeamEquipment | None,
    denominator: TeamEquipment | None,
) -> float | None:
    """Return display-rounded numerator / denominator if valid and denominator > 0."""
    exact = exact_team_equipment_ratio(numerator, denominator)
    return round(exact, 4) if exact is not None else None
