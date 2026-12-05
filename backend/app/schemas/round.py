"""Canonical round schema."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from .capabilities import DataCapability, DataQualityIssue
from .equipment import PlayerLoadout, TeamEquipment
from .events import Event


class ExplicitClutchRecord(BaseModel):
    """Explicit round-level clutch record supplied by an aggregate box-score source."""

    model_config = ConfigDict(extra="forbid")

    player_id: str
    player_team_id: str
    opponent_count: int = Field(ge=1, le=5)
    opponent_ids: list[str] = Field(default_factory=list)
    opponent_agents: list[str | None] = Field(default_factory=list)
    source_stat_type: str
    derivation_source: str = "published"


class ExplicitMultiKillRecord(BaseModel):
    """Explicit round-level multi-kill record supplied by an aggregate box-score source."""

    model_config = ConfigDict(extra="forbid")

    player_id: str
    player_team_id: str
    kill_count: int = Field(ge=2, le=5)
    opponent_ids: list[str] = Field(default_factory=list)
    opponent_agents: list[str | None] = Field(default_factory=list)
    source_stat_type: str
    derivation_source: str = "published"


class Round(BaseModel):
    """Canonical normalized round containing ordered events, loadouts, and capabilities."""

    model_config = ConfigDict(extra="forbid")

    round_id: str
    round_number: int = Field(ge=1)
    map_id: str
    attacking_team_id: str | None = None
    defending_team_id: str | None = None
    winner_team_id: str | None = None
    score_before: dict[str, int] = Field(default_factory=dict)
    score_after: dict[str, int] = Field(default_factory=dict)
    start_loadouts: list[PlayerLoadout] = Field(default_factory=list)
    team_equipment: dict[str, TeamEquipment] = Field(default_factory=dict)
    events: list[Event] = Field(default_factory=list)
    ending_reason: str | None = None
    capabilities: DataCapability = Field(default_factory=DataCapability)
    data_quality_issues: list[DataQualityIssue] = Field(default_factory=list)
    snapshot_selection_method: str | None = None
    is_complete: bool = True
    explicit_clutch_records: list[ExplicitClutchRecord] = Field(default_factory=list)
    explicit_multikill_records: list[ExplicitMultiKillRecord] = Field(default_factory=list)
    source_bank_totals: dict[str, int] = Field(default_factory=dict)
    round_review_only: bool = False
