"""Versioned deterministic configuration for upset detection and temporal analysis."""

from __future__ import annotations

import hashlib
import json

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

    @property
    def config_fingerprint(self) -> str:
        """Deterministic SHA-256 fingerprint across all output-affecting detector settings."""
        payload = {
            "rule_version": self.rule_version,
            "min_advantage_margin": self.min_advantage_margin,
            "min_clutch_opponents": self.min_clutch_opponents,
            "max_winner_equipment_ratio": self.max_winner_equipment_ratio,
            "answering_kill_window_seconds": self.answering_kill_window_seconds,
            "spike_detonation_seconds": self.spike_detonation_seconds,
            "max_evidence_facts": self.max_evidence_facts,
            "trigger_priority": [t.value for t in self.trigger_priority],
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:16]


DEFAULT_TRIGGER_CONFIG_FINGERPRINT = TriggerConfig().config_fingerprint
