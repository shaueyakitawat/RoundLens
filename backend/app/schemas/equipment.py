"""Canonical player loadout and team equipment valuation schemas."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class ValuationMethod(str, Enum):
    """Explicitly distinguishes derived weapon+armor totals from full official economy."""

    DERIVED_WEAPON_PLUS_ARMOR = "DERIVED_WEAPON_PLUS_ARMOR"
    SOURCE_LOADOUT_VALUE = "SOURCE_LOADOUT_VALUE"
    UNAVAILABLE = "UNAVAILABLE"


class ArmorCategory(str, Enum):
    """Canonical shield tier derived from starting snapshot armor points."""

    NONE = "NONE"
    LIGHT = "LIGHT"
    HEAVY = "HEAVY"
    DAMAGED_HEAVY = "DAMAGED_HEAVY"
    DAMAGED_LIGHT_OR_UNKNOWN = "DAMAGED_LIGHT_OR_UNKNOWN"
    UNKNOWN = "UNKNOWN"


class LoadoutQualityStatus(str, Enum):
    """Quality indicator for an individual player's normalized starting loadout."""

    VERIFIED = "VERIFIED"
    PARTIAL = "PARTIAL"
    UNCERTAIN = "UNCERTAIN"
    MISSING = "MISSING"


class PlayerLoadout(BaseModel):
    """Normalized starting loadout for one player in one round."""

    model_config = ConfigDict(extra="forbid")

    player_id: str
    team_id: str
    starting_weapons: list[str] = Field(default_factory=list)
    primary_weapon_id: str | None = None
    primary_weapon_name: str | None = None
    starting_armor_points: float | None = None
    armor_category: ArmorCategory = ArmorCategory.UNKNOWN
    weapon_price: int | None = None
    armor_price: int | None = None
    utility_value: int | None = None
    total_value: int | None = None
    valuation_method: ValuationMethod = ValuationMethod.DERIVED_WEAPON_PLUS_ARMOR
    data_quality_status: LoadoutQualityStatus = LoadoutQualityStatus.VERIFIED
    notes: list[str] = Field(default_factory=list)


class TeamEquipment(BaseModel):
    """Team-level comparable starting equipment summary for one round."""

    model_config = ConfigDict(extra="forbid")

    team_id: str
    equipment_value: int | None = None
    verified_player_count: int = 0
    expected_player_count: int = 5
    valuation_method: ValuationMethod = ValuationMethod.DERIVED_WEAPON_PLUS_ARMOR
    missing_fields: list[str] = Field(default_factory=list)
    comparison_eligible: bool = False
    notes: list[str] = Field(default_factory=list)
