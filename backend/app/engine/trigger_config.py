"""Versioned deterministic configuration for upset detection and temporal analysis."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.triggers import TriggerType


class TriggerConfig(BaseModel):
    """Configurable, versioned heuristics for deterministic round analysis."""

    model_config = ConfigDict(extra="forbid")

    rule_version: str = "1.0.0"
    min_advantage_margin: int = Field(default=2, ge=1)
    min_clutch_opponents: int = Field(default=2, ge=1)
    max_winner_equipment_ratio: float = Field(default=0.60, gt=0.0, le=1.0)
    answering_kill_window_seconds: float = Field(default=5.0, gt=0.0)
    spike_detonation_seconds: float = Field(default=45.0, gt=0.0)
    max_evidence_facts: int = Field(default=6, ge=1)
    trigger_priority: list[TriggerType] = Field(
        default_factory=lambda: [
            TriggerType.CLUTCH,
            TriggerType.ADVANTAGE_REVERSAL,
            TriggerType.ECONOMY_UPSET,
        ]
    )
