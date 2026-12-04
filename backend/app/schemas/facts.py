"""Typed contextual fact registry schemas (v2.1.0) with strict discriminated payloads."""

from __future__ import annotations

from enum import Enum
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

FACT_SCHEMA_VERSION = "2.1.0"


class EvidenceStatus(str, Enum):
    """Epistemic status separating deterministic facts from model interpretation."""

    OBSERVED = "OBSERVED"
    DERIVED = "DERIVED"
    UNAVAILABLE = "UNAVAILABLE"


class FactRelevanceCategory(str, Enum):
    """Contextual intelligence family for a derived or observed fact."""

    OPENING = "OPENING"
    NUMERICAL_SWING = "NUMERICAL_SWING"
    UNANSWERED_RUN = "UNANSWERED_RUN"
    TIMING = "TIMING"
    INDIVIDUAL_CONTRIBUTION = "INDIVIDUAL_CONTRIBUTION"
    EQUIPMENT_WEAPON = "EQUIPMENT_WEAPON"
    OBJECTIVE = "OBJECTIVE"
    RESURRECTION_TEMP_STATE = "RESURRECTION_TEMP_STATE"


class FactType(str, Enum):
    """Closed registry of supported deterministic contextual fact types."""

    OPENING_KILL = "OPENING_KILL"
    ADVANTAGE_PEAK = "ADVANTAGE_PEAK"
    PARITY_RESTORED = "PARITY_RESTORED"
    ADVANTAGE_TRANSFERRED = "ADVANTAGE_TRANSFERRED"
    OBJECTIVE_WIN_AGAINST_NUMBERS = "OBJECTIVE_WIN_AGAINST_NUMBERS"
    UNANSWERED_ELIMINATION_SEQUENCE = "UNANSWERED_ELIMINATION_SEQUENCE"
    PLAYER_MULTI_KILL = "PLAYER_MULTI_KILL"
    CLUTCH_PERFORMANCE = "CLUTCH_PERFORMANCE"
    EQUIPMENT_DISPARITY = "EQUIPMENT_DISPARITY"
    UNDER_EQUIPPED_KILL_WEAPONS = "UNDER_EQUIPPED_KILL_WEAPONS"
    OBSERVED_WEAPON_CHANGE = "OBSERVED_WEAPON_CHANGE"
    SPIKE_PLANT_CONTEXT = "SPIKE_PLANT_CONTEXT"
    OBJECTIVE_RESOLUTION = "OBJECTIVE_RESOLUTION"
    RESURRECTION_IMPACT = "RESURRECTION_IMPACT"
    TEMPORARY_DOWNED_STATE = "TEMPORARY_DOWNED_STATE"


def _validate_team_counts(counts: dict[str, int] | None, *, allow_zero: bool = True) -> dict[str, int] | None:
    if counts is None:
        return None
    if len(counts) != 2:
        raise ValueError(f"Team alive counts must contain exactly 2 teams; got {len(counts)}.")
    min_v = 0 if allow_zero else 1
    for tid, val in counts.items():
        if not tid:
            raise ValueError("Team ID in team counts cannot be empty.")
        if val < min_v or val > 5:
            raise ValueError(f"Player count {val} for {tid} out of valid range [{min_v}, 5].")
    return counts


class OpeningKillPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact_type: Literal[FactType.OPENING_KILL] = FactType.OPENING_KILL
    killer_id: str = Field(min_length=1)
    killer_team_id: str | None = None
    victim_id: str = Field(min_length=1)
    victim_team_id: str | None = None
    weapon_name: str | None = None
    elapsed_seconds: float | None = Field(default=None, ge=0.0)
    alive_before: dict[str, int] | None = None
    alive_after: dict[str, int] | None = None
    opening_team_won: bool
    opening_lead_lost: bool

    @model_validator(mode="after")
    def _check_entities(self) -> OpeningKillPayload:
        if self.killer_id == self.victim_id:
            raise ValueError("OPENING_KILL cannot attribute self-kill.")
        if self.killer_team_id and self.victim_team_id and self.killer_team_id == self.victim_team_id:
            raise ValueError("OPENING_KILL cannot attribute a team-kill.")
        _validate_team_counts(self.alive_before)
        _validate_team_counts(self.alive_after)
        return self


class AdvantagePeakPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact_type: Literal[FactType.ADVANTAGE_PEAK] = FactType.ADVANTAGE_PEAK
    losing_team_id: str = Field(min_length=1)
    winning_team_id: str = Field(min_length=1)
    loser_surviving: int = Field(ge=1, le=5)
    winner_surviving: int = Field(ge=1, le=5)
    advantage_margin: int = Field(ge=1, le=4)
    earliest_loser_surviving: int = Field(ge=1, le=5)
    earliest_winner_surviving: int = Field(ge=1, le=5)
    elapsed_seconds: float | None = Field(default=None, ge=0.0)
    surviving_loser_player_ids: list[str] = Field(default_factory=list)
    surviving_winner_player_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_orientation(self) -> AdvantagePeakPayload:
        if self.losing_team_id == self.winning_team_id:
            raise ValueError("losing_team_id and winning_team_id must differ.")
        if self.loser_surviving - self.winner_surviving != self.advantage_margin:
            raise ValueError("advantage_margin must equal loser_surviving - winner_surviving.")
        return self


class ParityRestoredPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact_type: Literal[FactType.PARITY_RESTORED] = FactType.PARITY_RESTORED
    restoring_player_id: str | None = None
    alive_at_parity: dict[str, int] | None = None
    seconds_from_earliest_advantage: float | None = Field(default=None, ge=0.0)

    @model_validator(mode="after")
    def _check_parity(self) -> ParityRestoredPayload:
        if self.alive_at_parity is not None:
            _validate_team_counts(self.alive_at_parity, allow_zero=False)
            vals = list(self.alive_at_parity.values())
            if vals[0] != vals[1]:
                raise ValueError(f"PARITY_RESTORED requires equal alive counts; got {vals}.")
        return self


class AdvantageTransferredPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact_type: Literal[FactType.ADVANTAGE_TRANSFERRED] = FactType.ADVANTAGE_TRANSFERRED
    winning_team_id: str = Field(min_length=1)
    losing_team_id: str = Field(min_length=1)
    transferring_player_id: str | None = None
    alive_after_transfer: dict[str, int]
    elapsed_seconds: float | None = Field(default=None, ge=0.0)

    @model_validator(mode="after")
    def _check_transfer(self) -> AdvantageTransferredPayload:
        if self.winning_team_id == self.losing_team_id:
            raise ValueError("winning_team_id and losing_team_id must differ.")
        _validate_team_counts(self.alive_after_transfer)
        if self.winning_team_id not in self.alive_after_transfer or self.losing_team_id not in self.alive_after_transfer:
            raise ValueError("alive_after_transfer must reference winning and losing teams.")
        if self.alive_after_transfer[self.winning_team_id] <= self.alive_after_transfer[self.losing_team_id]:
            raise ValueError("ADVANTAGE_TRANSFERRED requires winning team surviving > losing team surviving.")
        return self


class ObjectiveWinAgainstNumbersPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact_type: Literal[FactType.OBJECTIVE_WIN_AGAINST_NUMBERS] = FactType.OBJECTIVE_WIN_AGAINST_NUMBERS
    ending_reason: str | None = None
    final_competitive_counts: dict[str, int | None]
    parity_restored: Literal[False] = False


class UnansweredEliminationSequencePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact_type: Literal[FactType.UNANSWERED_ELIMINATION_SEQUENCE] = (
        FactType.UNANSWERED_ELIMINATION_SEQUENCE
    )
    team_id: str = Field(min_length=1)
    elimination_count: int = Field(ge=2, le=5)
    killer_ids: list[str] = Field(min_length=2, max_length=5)
    victim_ids: list[str] = Field(min_length=2, max_length=5)
    weapons: list[str | None] = Field(default_factory=list)
    alive_before: dict[str, int] | None = None
    alive_after: dict[str, int] | None = None
    duration_seconds: float | None = Field(default=None, ge=0.0)
    answering_kill_window_seconds: float | None = Field(default=None, ge=0.0)
    answering_kill_status: Literal[
        "NO_OPPOSING_KILL_WITHIN_WINDOW",
        "OPPOSING_KILL_AFTER_WINDOW",
        "NO_OPPOSING_KILL_IN_ROUND",
        "OPPOSING_KILL_WITHIN_WINDOW",
    ] | None = None
    seconds_to_next_opposing_kill: float | None = Field(default=None, ge=0.0)
    resurrection_during_sequence: bool = False

    @model_validator(mode="after")
    def _check_lengths(self) -> UnansweredEliminationSequencePayload:
        if len(self.killer_ids) != self.elimination_count or len(self.victim_ids) != self.elimination_count:
            raise ValueError("killer_ids and victim_ids lengths must equal elimination_count.")
        _validate_team_counts(self.alive_before)
        _validate_team_counts(self.alive_after)
        return self


class PlayerMultiKillPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact_type: Literal[FactType.PLAYER_MULTI_KILL] = FactType.PLAYER_MULTI_KILL
    player_id: str = Field(min_length=1)
    team_id: str = Field(min_length=1)
    kill_count: int = Field(ge=2, le=5)
    victim_ids: list[str] = Field(min_length=2, max_length=5)
    weapons: list[str | None] = Field(default_factory=list)
    span_seconds: float | None = Field(default=None, ge=0.0)

    @model_validator(mode="after")
    def _check_counts(self) -> PlayerMultiKillPayload:
        if len(self.victim_ids) != self.kill_count:
            raise ValueError("victim_ids length must match kill_count.")
        if self.player_id in self.victim_ids:
            raise ValueError("PLAYER_MULTI_KILL cannot include self-kills.")
        return self


class ClutchPerformancePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact_type: Literal[FactType.CLUTCH_PERFORMANCE] = FactType.CLUTCH_PERFORMANCE
    clutch_player_id: str = Field(min_length=1)
    winning_team_id: str = Field(min_length=1)
    losing_team_id: str = Field(min_length=1)
    opponent_count: int = Field(ge=2, le=5)
    initial_opponent_count: int = Field(ge=2, le=5)
    remaining_opponent_ids: list[str] = Field(min_length=2, max_length=5)
    clutch_category: str = Field(min_length=1)
    starting_objective_state: str = Field(min_length=1)
    subsequent_clutch_player_kills: int = Field(ge=0, le=5)
    objective_interaction_count: int = Field(ge=0)
    ending_reason: str | None = None

    @model_validator(mode="after")
    def _check_clutch(self) -> ClutchPerformancePayload:
        if self.winning_team_id == self.losing_team_id:
            raise ValueError("winning_team_id and losing_team_id must differ.")
        if self.opponent_count < self.initial_opponent_count:
            raise ValueError("Peak opponent_count cannot be smaller than initial_opponent_count.")
        if self.clutch_player_id in self.remaining_opponent_ids:
            raise ValueError("clutch_player_id cannot be in remaining_opponent_ids.")
        return self


class EquipmentDisparityPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact_type: Literal[FactType.EQUIPMENT_DISPARITY] = FactType.EQUIPMENT_DISPARITY
    winning_team_id: str = Field(min_length=1)
    losing_team_id: str = Field(min_length=1)
    winner_equipment_value: int = Field(ge=0)
    loser_equipment_value: int = Field(gt=0)
    equipment_ratio: float = Field(ge=0.0)
    equipment_value_difference: int
    valuation_method: Literal["DERIVED_WEAPON_PLUS_ARMOR"] = "DERIVED_WEAPON_PLUS_ARMOR"
    utility_excluded: Literal[True] = True
    winner_starting_weapons: list[str | None] = Field(default_factory=list)
    loser_starting_weapons: list[str | None] = Field(default_factory=list)
    damaged_armor_uncertainty: bool = False

    @model_validator(mode="after")
    def _check_orientation_and_diff(self) -> EquipmentDisparityPayload:
        if self.winning_team_id == self.losing_team_id:
            raise ValueError("winning_team_id and losing_team_id must differ.")
        if self.winner_equipment_value - self.loser_equipment_value != self.equipment_value_difference:
            raise ValueError("equipment_value_difference mismatch with team equipment values.")
        return self


class UnderEquippedKillWeaponEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1)
    killer_id: str = Field(min_length=1)
    victim_id: str = Field(min_length=1)
    weapon_name: str | None = None
    weapon_price: int | None = Field(default=None, ge=0)
    loser_mean_player_equipment: float | None = Field(default=None, ge=0.0)
    verified_lower_cost_than_loser_average: bool | None = None


class UnderEquippedKillWeaponsPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact_type: Literal[FactType.UNDER_EQUIPPED_KILL_WEAPONS] = FactType.UNDER_EQUIPPED_KILL_WEAPONS
    team_id: str = Field(min_length=1)
    kill_weapons: list[UnderEquippedKillWeaponEntry] = Field(min_length=1)
    unknown_weapon_count: int = Field(ge=0)
    verified_priced_kill_count: int = Field(ge=0)
    lower_priced_kill_count: int | None = Field(default=None, ge=0)


class ObservedWeaponChangePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact_type: Literal[FactType.OBSERVED_WEAPON_CHANGE] = FactType.OBSERVED_WEAPON_CHANGE
    player_id: str = Field(min_length=1)
    starting_weapons: list[str] = Field(default_factory=list)
    observed_kill_weapon: str = Field(min_length=1)
    acquisition_provenance: Literal["UNOBSERVED"] = "UNOBSERVED"


class SpikePlantContextPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact_type: Literal[FactType.SPIKE_PLANT_CONTEXT] = FactType.SPIKE_PLANT_CONTEXT
    planting_team_id: str | None = None
    planter_id: str | None = None
    spike_site: str | None = None
    elapsed_seconds: float | None = Field(default=None, ge=0.0)
    surviving_counts_at_plant: dict[str, int] | None = None

    @model_validator(mode="after")
    def _check_counts(self) -> SpikePlantContextPayload:
        _validate_team_counts(self.surviving_counts_at_plant)
        return self


class ObjectiveResolutionPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact_type: Literal[FactType.OBJECTIVE_RESOLUTION] = FactType.OBJECTIVE_RESOLUTION
    objective_status: str = Field(min_length=1)
    ending_reason: str | None = None
    is_derived: bool
    defuse_attempts: int = Field(ge=0)
    defuse_interruptions: int = Field(ge=0)
    defuse_checkpoints: int = Field(ge=0)
    plant_to_detonation_seconds: float | None = Field(default=None, ge=0.0)
    plant_to_defuse_seconds: float | None = Field(default=None, ge=0.0)
    estimated_seconds_remaining_at_final_defuse_start: float | None = None


class ResurrectionImpactPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact_type: Literal[FactType.RESURRECTION_IMPACT] = FactType.RESURRECTION_IMPACT
    reviver_id: str | None = None
    revived_player_id: str = Field(min_length=1)
    alive_before: dict[str, int] | None = None
    alive_after: dict[str, int] | None = None
    subsequent_kills_by_revived_player: int = Field(ge=0, le=5)
    subsequent_spike_plant_by_revived_player: bool
    subsequent_defuse_action_by_revived_player: bool

    @model_validator(mode="after")
    def _check_alive(self) -> ResurrectionImpactPayload:
        _validate_team_counts(self.alive_before)
        _validate_team_counts(self.alive_after)
        return self


class TemporaryDownedStatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact_type: Literal[FactType.TEMPORARY_DOWNED_STATE] = FactType.TEMPORARY_DOWNED_STATE
    downed_player_id: str = Field(min_length=1)
    downed_by_id: str | None = None
    recovered: bool
    recovered_by_id: str | None = None


ContextualFactPayload = Annotated[
    Union[
        OpeningKillPayload,
        AdvantagePeakPayload,
        ParityRestoredPayload,
        AdvantageTransferredPayload,
        ObjectiveWinAgainstNumbersPayload,
        UnansweredEliminationSequencePayload,
        PlayerMultiKillPayload,
        ClutchPerformancePayload,
        EquipmentDisparityPayload,
        UnderEquippedKillWeaponsPayload,
        ObservedWeaponChangePayload,
        SpikePlantContextPayload,
        ObjectiveResolutionPayload,
        ResurrectionImpactPayload,
        TemporaryDownedStatePayload,
    ],
    Field(discriminator="fact_type"),
]

# Mandatory vs optional capabilities by FactType using exact DataCapability field names.
MANDATORY_CAPABILITIES_BY_FACT_TYPE: dict[FactType, tuple[str, ...]] = {
    FactType.OPENING_KILL: ("ordered_kills", "reliable_player_identities"),
    FactType.ADVANTAGE_PEAK: ("ordered_kills", "reliable_alive_states"),
    FactType.PARITY_RESTORED: ("ordered_kills", "reliable_alive_states"),
    FactType.ADVANTAGE_TRANSFERRED: ("ordered_kills", "reliable_alive_states"),
    FactType.OBJECTIVE_WIN_AGAINST_NUMBERS: (
        "reliable_alive_states",
        "objective_events",
        "verified_round_outcomes",
    ),
    FactType.UNANSWERED_ELIMINATION_SEQUENCE: ("ordered_kills", "reliable_alive_states"),
    FactType.PLAYER_MULTI_KILL: ("ordered_kills", "reliable_player_identities"),
    FactType.CLUTCH_PERFORMANCE: (
        "ordered_kills",
        "reliable_alive_states",
        "verified_round_outcomes",
    ),
    FactType.EQUIPMENT_DISPARITY: ("starting_team_equipment_values", "individual_loadouts"),
    FactType.UNDER_EQUIPPED_KILL_WEAPONS: (
        "ordered_kills",
        "starting_team_equipment_values",
    ),
    FactType.OBSERVED_WEAPON_CHANGE: ("individual_loadouts", "kill_weapons"),
    FactType.SPIKE_PLANT_CONTEXT: ("objective_events",),
    FactType.OBJECTIVE_RESOLUTION: ("objective_events", "verified_round_outcomes"),
    FactType.RESURRECTION_IMPACT: ("resurrection_handling", "reliable_alive_states"),
    FactType.TEMPORARY_DOWNED_STATE: ("temporary_life_state_handling",),
}


class ContextualFact(BaseModel):
    """Deterministic, source-referenced contextual fact with validated typed payload."""

    model_config = ConfigDict(extra="forbid")

    fact_id: str = Field(min_length=1)
    round_id: str = Field(min_length=1)
    fact_type: FactType
    payload: ContextualFactPayload
    subject_team_id: str | None = None
    subject_player_id: str | None = None
    supporting_event_ids: list[str] = Field(default_factory=list)
    supporting_state_ids: list[str] = Field(default_factory=list)
    supporting_data_paths: list[str] = Field(default_factory=list)
    required_capabilities: list[str] = Field(default_factory=list)
    optional_capabilities_used: list[str] = Field(default_factory=list)
    evidence_status: EvidenceStatus
    derivation_method: str = Field(min_length=1)
    limitations: list[str] = Field(default_factory=list)
    relevance_category: FactRelevanceCategory
    schema_version: str = FACT_SCHEMA_VERSION

    @model_validator(mode="after")
    def _check_compatibility_and_references(self) -> ContextualFact:
        if self.payload.fact_type != self.fact_type:
            raise ValueError(
                f"Fact type {self.fact_type.value} incompatible with payload {self.payload.fact_type.value}."
            )
        if not (
            self.supporting_event_ids
            or self.supporting_state_ids
            or self.supporting_data_paths
        ):
            raise ValueError(
                f"Fact {self.fact_id} must cite at least one event, state, or data-path reference."
            )
        return self
