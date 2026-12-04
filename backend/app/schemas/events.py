"""Canonical event types and normalized event schema."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CanonicalEventType(str, Enum):
    """Source-independent canonical event taxonomy."""

    ROUND_START = "ROUND_START"
    PHASE_CHANGE = "PHASE_CHANGE"
    ROUND_ACTIVE_START = "ROUND_ACTIVE_START"
    KILL = "KILL"
    PLAYER_DOWNED = "PLAYER_DOWNED"
    PLAYER_RECOVERED = "PLAYER_RECOVERED"
    PLAYER_REVIVED = "PLAYER_REVIVED"
    SPIKE_PLANT_STARTED = "SPIKE_PLANT_STARTED"
    SPIKE_PLANT_STOPPED = "SPIKE_PLANT_STOPPED"
    SPIKE_PLANTED = "SPIKE_PLANTED"
    SPIKE_DEFUSE_STARTED = "SPIKE_DEFUSE_STARTED"
    SPIKE_DEFUSE_STOPPED = "SPIKE_DEFUSE_STOPPED"
    SPIKE_DEFUSE_CHECKPOINT = "SPIKE_DEFUSE_CHECKPOINT"
    SPIKE_DEFUSED = "SPIKE_DEFUSED"
    SPIKE_DETONATED = "SPIKE_DETONATED"
    ROUND_DECIDED = "ROUND_DECIDED"
    ROUND_END = "ROUND_END"
    UNKNOWN = "UNKNOWN"


class EventCategory(str, Enum):
    """Separates competitive gameplay events from post-decision or cleanup records."""

    COMPETITIVE = "COMPETITIVE"
    POST_DECISION = "POST_DECISION"
    NONCOMPETITIVE_CLEANUP = "NONCOMPETITIVE_CLEANUP"


class Event(BaseModel):
    """Canonical normalized event preserving deterministic IDs, sequence, and provenance."""

    model_config = ConfigDict(extra="forbid")

    event_id: str
    round_id: str
    source_sequence_number: int | None = None
    sequence_index: int = Field(ge=0)
    event_type: CanonicalEventType
    event_category: EventCategory = EventCategory.COMPETITIVE
    elapsed_seconds: float | None = None
    active_elapsed_seconds: float | None = None
    raw_event_time_seconds: float | None = None
    included_pauses_seconds: float | None = None
    wall_time: str | None = None
    actor_player_id: str | None = None
    target_player_id: str | None = None
    actor_team_id: str | None = None
    weapon_id: str | None = None
    weapon_name: str | None = None
    spike_site: str | None = None
    source_event_type: str
    source_reference: str
    metadata: dict[str, Any] = Field(default_factory=dict)
