"""Capability flags, structured data-quality issues, and provenance schemas."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CapabilityStatus(str, Enum):
    """Availability and reliability status of an analytical capability."""

    VERIFIED = "VERIFIED"
    PARTIAL = "PARTIAL"
    UNRELIABLE = "UNRELIABLE"
    MISSING = "MISSING"
    NOT_EVALUATED = "NOT_EVALUATED"


class IssueSeverity(str, Enum):
    """Severity level of a normalization or state-reconstruction quality issue."""

    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class DataQualityIssue(BaseModel):
    """Structured diagnostic emitted during normalization or state reconstruction."""

    model_config = ConfigDict(extra="forbid")

    issue_code: str
    severity: IssueSeverity
    affected_round: int | None = None
    affected_event: str | None = None
    explanation: str
    affected_capabilities: list[str] = Field(default_factory=list)


class DataCapability(BaseModel):
    """Dataset-level or round-level capability gating flags."""

    model_config = ConfigDict(extra="forbid")

    ordered_kills: CapabilityStatus = CapabilityStatus.NOT_EVALUATED
    reliable_player_identities: CapabilityStatus = CapabilityStatus.NOT_EVALUATED
    reliable_alive_states: CapabilityStatus = CapabilityStatus.NOT_EVALUATED
    reliable_timestamps: CapabilityStatus = CapabilityStatus.NOT_EVALUATED
    starting_team_equipment_values: CapabilityStatus = CapabilityStatus.NOT_EVALUATED
    individual_loadouts: CapabilityStatus = CapabilityStatus.NOT_EVALUATED
    kill_weapons: CapabilityStatus = CapabilityStatus.NOT_EVALUATED
    objective_events: CapabilityStatus = CapabilityStatus.NOT_EVALUATED
    resurrection_handling: CapabilityStatus = CapabilityStatus.NOT_EVALUATED
    temporary_life_state_handling: CapabilityStatus = CapabilityStatus.NOT_EVALUATED
    verified_round_outcomes: CapabilityStatus = CapabilityStatus.NOT_EVALUATED
    explicit_clutch_events: CapabilityStatus = CapabilityStatus.NOT_EVALUATED


class SourceProvenance(BaseModel):
    """Audit trail for upstream source identity, hashes, and usage constraints."""

    model_config = ConfigDict(extra="forbid")

    source_provider: str
    source_url: str
    dataset_hash: str
    schema_version: str
    retrieved_at: str | None = None
    attribution_notice: str | None = None
    permissions: dict[str, str] = Field(default_factory=dict)
    raw_source_files: dict[str, str] = Field(default_factory=dict)
    extra: dict[str, Any] = Field(default_factory=dict)
