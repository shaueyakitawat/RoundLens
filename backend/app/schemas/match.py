"""Canonical Team, Player, Map, and Match schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from .capabilities import SourceProvenance
from .round import Round


class Team(BaseModel):
    """Canonical participating team."""

    model_config = ConfigDict(extra="forbid")

    team_id: str
    name: str
    short_name: str | None = None
    source_identifier: str


class Player(BaseModel):
    """Canonical match participant; display_name is never used as primary key."""

    model_config = ConfigDict(extra="forbid")

    player_id: str
    display_name: str
    team_id: str
    agent_name: str | None = None
    source_identifier: str


class Map(BaseModel):
    """Canonical played map within a match series."""

    model_config = ConfigDict(extra="forbid")

    map_id: str
    map_name: str
    source_map_codename: str | None = None
    final_score: dict[str, int] | None = None
    winner_team_id: str | None = None
    players: list[Player] = Field(default_factory=list)
    rounds: list[Round] = Field(default_factory=list)
    source_identifier: str


class Match(BaseModel):
    """Top-level canonical match container retaining provenance and dataset hashes."""

    model_config = ConfigDict(extra="forbid")

    canonical_schema_version: str = "2.0.0"
    match_id: str
    tournament_name: str | None = None
    match_date: str | None = None
    teams: list[Team] = Field(default_factory=list)
    maps: list[Map] = Field(default_factory=list)
    source_provider: str
    source_url: str
    dataset_hash: str
    schema_version: str
    provenance: SourceProvenance
